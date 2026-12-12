package com.halo.decomp;

import java.io.*;
import java.net.Socket;
import java.nio.ByteBuffer;
import java.nio.channels.SeekableByteChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.*;

/** Frozen lobby map catalog. Only the selected quick match or playlist,
 * plus referenced CE resources, is exposed on the existing LAN listener. */
final class LobbyMapTransfer {
    static final int MAGIC=0x484c4d31; // HLM1
    static final int MAX_FILES=MatchWorkshop.MAX_ENTRIES+3;
    private static final int LIST=1, GET=2, OK=0, DENIED=2;
    private LobbyMapTransfer() { }

    static final class Offer {
        final String key;
        final long size;
        final byte[] digest;
        Offer(String key,long size,byte[] digest)throws IOException {
            checkedKey(key);
            if(size<(resource(key)?16:2049)||size>LanMapTransfer.MAX_MAP||digest==null||digest.length!=32)
                throw new IOException("Invalid lobby map metadata");
            this.key=key;this.size=size;this.digest=digest.clone();
        }
        String identity(){return key+":"+size+":"+LanMapTransfer.hex(digest);}
    }
    static final class Source {
        final Offer offer;
        final File file;
        final long modified;
        Source(Offer offer,File file,long modified){this.offer=offer;this.file=file;this.modified=modified;}
    }
    private static boolean resource(String key){return key.startsWith("resource:");}
    private static void checkedKey(String key)throws IOException {
        try {
            if(key!=null&&resource(key)) {
                if(!LanCustomMapTransfer.resource(key.substring(9)))throw new IllegalArgumentException();
            }else MatchWorkshop.checkedMap(key);
        }catch(IllegalArgumentException bad){throw new IOException("Invalid lobby map identifier",bad);}
    }
    private static Set<String> maps(LobbyModel.Plan plan) {
        Set<String> result=new LinkedHashSet<>();
        for(MatchWorkshop.Entry entry:plan.entries)result.add(entry.map);
        return result;
    }
    private static File target(File root,String key)throws IOException {
        checkedKey(key);
        boolean custom=key.startsWith("ce:")||resource(key);
        File dir=new File(root,custom?"custom_maps":"maps");
        if(Files.isSymbolicLink(dir.toPath())||(dir.exists()&&!dir.isDirectory()))
            throw new IOException("Unsafe map folder");
        String name=resource(key)?key.substring(9):(custom?key.substring(3):MatchWorkshop.campaignMap(key)?key.substring(9):key)+".map";
        if(custom)return LanCustomMapTransfer.target(root,name);
        File file=new File(dir,name);
        if(Files.isSymbolicLink(file.toPath()))throw new IOException("Unsafe map file");
        return file;
    }
    private static void validate(File file,String key)throws IOException {
        if(resource(key))CustomMapImporter.validateImport(file,key.substring(9));
        else NativeLobbyMatch.validateMapFile(file,key);
    }
    static List<Source> catalog(File root,LobbyModel.Plan plan,
            LanMapTransfer.Progress progress,LanMapTransfer.Stop stop)throws IOException {
        Set<String> keys=maps(plan);
        for(String map:new ArrayList<>(keys)) {
            File file=target(root,map);validate(file,map);
            if(map.startsWith("ce:"))
                for(String required:CeResourceAudit.requiredResources(file))keys.add("resource:"+required);
        }
        List<Source> result=new ArrayList<>();
        for(String key:keys) {
            LanMapTransfer.canceled(stop);
            File file=target(root,key);
            progress.show("Checking "+file.getName()+" ("+(result.size()+1)+"/"+keys.size()+")…");
            long size=file.length(),modified=file.lastModified();
            validate(file,key);
            Offer offer=new Offer(key,size,LanMapTransfer.hash(file,stop));
            if(size!=file.length()||modified!=file.lastModified())throw new IOException(key+" changed while checking");
            result.add(new Source(offer,file,modified));
        }
        return Collections.unmodifiableList(result);
    }
    private static void status(DataOutputStream out,int code)throws IOException {out.writeInt(MAGIC);out.writeByte(code);}
    private static void response(DataInputStream in)throws IOException {
        if(in.readInt()!=MAGIC||in.readUnsignedByte()!=OK)
            throw new IOException("Host is not sharing this match's maps. Return to the lobby and retry.");
    }
    static void serve(InputStream raw,OutputStream output,List<Source> sources)throws IOException {
        DataInputStream in=new DataInputStream(raw);
        DataOutputStream out=new DataOutputStream(new BufferedOutputStream(output,65536));
        if(in.readInt()!=MAGIC){status(out,DENIED);out.flush();return;}
        int op=in.readUnsignedByte();
        if(op==LIST) {
            if(sources.size()>MAX_FILES)throw new IOException("Too many lobby maps");
            status(out,OK);out.writeShort(sources.size());
            for(Source s:sources){out.writeUTF(s.offer.key);out.writeLong(s.offer.size);out.write(s.offer.digest);}
        }else if(op==GET) {
            String key=in.readUTF();byte[] digest=new byte[32];in.readFully(digest);
            long offset=in.readLong();int length=in.readInt();
            Source source=null;
            for(Source s:sources)if(s.offer.key.equals(key))source=s;
            if(source==null||offset<0||length<1||length>LanMapTransfer.CHUNK||
                    offset>source.offer.size-length||!Arrays.equals(digest,source.offer.digest)||
                    !Files.isRegularFile(source.file.toPath(),LinkOption.NOFOLLOW_LINKS)||
                    source.file.length()!=source.offer.size||source.file.lastModified()!=source.modified) {
                status(out,DENIED);out.flush();return;
            }
            try(SeekableByteChannel file=Files.newByteChannel(source.file.toPath(),StandardOpenOption.READ,LinkOption.NOFOLLOW_LINKS)) {
                if(file.size()!=source.offer.size){status(out,DENIED);out.flush();return;}
                file.position(offset);status(out,OK);out.writeLong(source.offer.size);
                out.writeLong(offset);out.writeInt(length);out.write(source.offer.digest);
                byte[] bytes=new byte[65536];int left=length;
                while(left>0) {
                    int n=file.read(ByteBuffer.wrap(bytes,0,Math.min(bytes.length,left)));
                    if(n<=0)throw new IOException("Map changed while sending");
                    out.write(bytes,0,n);left-=n;
                }
            }
        }else status(out,DENIED);
        out.flush();
    }
    private static Map<String,Offer> list(LanMapTransfer.Connect connect,Set<String> selected)throws IOException {
        try(Socket socket=connect.open()) {
            DataOutputStream out=new DataOutputStream(socket.getOutputStream());
            out.writeInt(MAGIC);out.writeByte(LIST);out.flush();
            DataInputStream in=new DataInputStream(socket.getInputStream());response(in);
            int count=in.readUnsignedShort();
            if(count>MAX_FILES)throw new IOException("Too many lobby maps");
            Map<String,Offer> offers=new LinkedHashMap<>();Set<String> aliases=new HashSet<>();
            for(int i=0;i<count;i++) {
                String key=in.readUTF();long size=in.readLong();byte[] digest=new byte[32];in.readFully(digest);
                Offer offer=new Offer(key,size,digest);
                if(!resource(key)&&!selected.contains(key)||!aliases.add(key.toLowerCase(Locale.ROOT)))
                    throw new IOException("Unexpected or duplicate lobby map");
                offers.put(key,offer);
            }
            for(String key:selected)if(!offers.containsKey(key))throw new IOException("Host is missing "+key);
            return offers;
        }
    }
    static void prepare(File root,LobbyModel.Plan plan,LanMapTransfer.Connect connect,
            LanMapTransfer.Progress progress,LanMapTransfer.Stop stop)throws IOException {
        prepare(root,plan,connect,progress,stop,null);
    }
    static void prepare(File root,LobbyModel.Plan plan,LanMapTransfer.Connect connect,
            LanMapTransfer.Progress progress,LanMapTransfer.Stop stop,LanCustomMapTransfer.Confirm confirm)throws IOException {
        Set<String> selected=maps(plan);
        LanMapTransfer.canceled(stop);
        Map<String,Offer> offers=list(connect,selected);
        Set<String> required=new LinkedHashSet<>();int index=0;
        for(String map:selected) {
            receive(root,offers.get(map),connect,progress,stop,confirm,++index,selected.size());
            if(map.startsWith("ce:"))
                for(String name:CeResourceAudit.requiredResources(target(root,map)))required.add("resource:"+name);
        }
        for(String key:required) {
            Offer offer=offers.get(key);
            if(offer==null)throw new IOException("Host is missing required "+key.substring(9));
            receive(root,offer,connect,progress,stop,confirm,++index,selected.size()+required.size());
        }
        for(String map:selected)validate(target(root,map),map);
        LanMapTransfer.canceled(stop);
        progress.show("All match maps ready");
    }
    private static void safe(File file,boolean directory)throws IOException {
        if(Files.isSymbolicLink(file.toPath())||(file.exists()&&(directory?!file.isDirectory():!file.isFile())))
            throw new IOException("Unsafe lobby download storage");
    }
    private static void receive(File root,Offer offer,LanMapTransfer.Connect connect,
            LanMapTransfer.Progress progress,LanMapTransfer.Stop stop,LanCustomMapTransfer.Confirm confirm,int index,int count)throws IOException {
        LanMapTransfer.canceled(stop);
        File destination=target(root,offer.key);
        String label=destination.getName()+" ("+index+"/"+count+")";
        LanCustomMapTransfer.Pending pending=null;
        if(offer.key.startsWith("ce:")||resource(offer.key)) {
            progress.show("Checking "+label+"…");
            String name=resource(offer.key)?offer.key.substring(9):offer.key.substring(3)+".map";
            pending=LanCustomMapTransfer.inspect(root,
                new LanCustomMapTransfer.Offer(name,offer.size,offer.digest),stop,confirm);
            if(pending.identical){validate(destination,offer.key);return;}
        }else if(Files.exists(destination.toPath(),LinkOption.NOFOLLOW_LINKS)) {
            progress.show("Checking "+label+"…");validate(destination,offer.key);
            if(destination.length()!=offer.size||!Arrays.equals(LanMapTransfer.hash(destination,stop),offer.digest))
                throw new IOException(destination.getName()+" differs from the host's map. No files overwritten.");
            return;
        }
        File dir=new File(root,"lobby-map-download");safe(dir,true);
        if(!dir.isDirectory()&&!dir.mkdir())throw new IOException("Cannot create lobby download folder");
        File part=new File(dir,"current.part"),meta=new File(dir,"current.key");safe(part,false);safe(meta,false);
        String old=meta.isFile()&&meta.length()<=256?
            new String(Files.readAllBytes(meta.toPath()),StandardCharsets.US_ASCII):"";
        if(!offer.identity().equals(old)||part.length()>offer.size) {
            Files.deleteIfExists(part.toPath());
            try(FileOutputStream out=new FileOutputStream(meta)) {
                out.write(offer.identity().getBytes(StandardCharsets.US_ASCII));out.getFD().sync();
            }
        }
        long offset=part.length();
        if(root.getUsableSpace()<offer.size-offset+16L*1024*1024)
            throw new IOException("Not enough storage to download "+destination.getName());
        while(offset<offer.size) {
            LanMapTransfer.canceled(stop);
            try(Socket socket=connect.open()) {
                int requested=(int)Math.min(LanMapTransfer.CHUNK,offer.size-offset);
                DataOutputStream out=new DataOutputStream(socket.getOutputStream());
                out.writeInt(MAGIC);out.writeByte(GET);out.writeUTF(offer.key);out.write(offer.digest);
                out.writeLong(offset);out.writeInt(requested);out.flush();
                DataInputStream in=new DataInputStream(new BufferedInputStream(socket.getInputStream(),65536));response(in);
                long size=in.readLong(),start=in.readLong();int length=in.readInt();
                byte[] digest=new byte[32];in.readFully(digest);
                if(size!=offer.size||start!=offset||length!=requested||!Arrays.equals(digest,offer.digest))
                    throw new IOException("Unexpected lobby map range");
                try(FileOutputStream file=new FileOutputStream(part,true)) {
                    try {
                        byte[] bytes=new byte[65536];int left=length;
                        while(left>0) {
                            LanMapTransfer.canceled(stop);
                            int n=in.read(bytes,0,Math.min(bytes.length,left));
                            if(n<0)throw new IOException("Map download interrupted. Start again to resume.");
                            if(n==0)continue;
                            file.write(bytes,0,n);left-=n;offset+=n;
                            progress.show("Downloading "+label+": "+(offset*100/offer.size)+"%");
                        }
                    }finally{file.getFD().sync();}
                }
            }
        }
        LanMapTransfer.canceled(stop);
        if(!Arrays.equals(LanMapTransfer.hash(part,stop),offer.digest)) {
            Files.deleteIfExists(part.toPath());throw new IOException("Map checksum failed; retry.");
        }
        try{validate(part,offer.key);}
        catch(IOException bad){Files.deleteIfExists(part.toPath());throw bad;}
        LanMapTransfer.canceled(stop);
        if(pending!=null) {
            if(offer.key.startsWith("ce:"))CeResourceAudit.requiredResources(part,destination.getName());
            pending.commit(root,part,stop);
            return;
        }
        // Private app storage and the launcher file-operation guard serialize writers.
        File parent=destination.getParentFile();safe(parent,true);
        if(!parent.isDirectory()&&!parent.mkdir())throw new IOException("Cannot create map folder");
        if(Files.exists(destination.toPath(),LinkOption.NOFOLLOW_LINKS))throw new IOException("Map was installed while downloading; retry.");
        Files.move(part.toPath(),destination.toPath());
    }
}
