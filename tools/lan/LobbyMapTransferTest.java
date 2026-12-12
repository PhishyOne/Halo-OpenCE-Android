package com.halo.decomp;

import java.io.*;
import java.net.*;
import java.nio.*;
import java.nio.file.*;
import java.util.*;
import java.util.concurrent.atomic.AtomicBoolean;

/** Real TCP transfers of asset-free caches through the production protocol. */
public final class LobbyMapTransferTest {
    static int checks;
    static void check(boolean value,String why){if(!value)throw new AssertionError(why);checks++;}
    interface Attempt {void run()throws Exception;}
    static void reject(Attempt test,String why)throws Exception {
        try{test.run();throw new AssertionError(why);}catch(IOException expected){checks++;}
    }
    static LobbyModel.Plan plan(String... maps) {
        List<MatchWorkshop.Entry> entries=new ArrayList<>();
        MatchWorkshop.Entry e=MatchWorkshop.Library.empty().quick;
        for(String map:maps)entries.add(new MatchWorkshop.Entry(map,e.preset,e.bots,e.killstreak));
        return new LobbyModel.Plan("Tonight",maps.length>1,false,false,entries);
    }
    static byte[] map(String name,boolean ce,int length,boolean external) {
        byte[] data=new byte[length];ByteBuffer b=ByteBuffer.wrap(data).order(ByteOrder.LITTLE_ENDIAN);
        b.putInt(0,0x68656164).putInt(4,ce?609:5).putInt(8,length).putInt(16,2048).putInt(20,128)
            .putShort(96,(short)1).putInt(2044,0x666f6f74);
        System.arraycopy(name.getBytes(java.nio.charset.StandardCharsets.US_ASCII),0,data,32,name.length());
        if(ce){
            b.putInt(2048,0x40440028).putInt(2060,1).putInt(2084,0x74616773);
            b.putInt(2088,0x6269746d).putInt(2104,0x40440060).putInt(2112,external?1:0);
            data[2144]='x';
        }
        return data;
    }
    static class Peer implements AutoCloseable {
        final ServerSocket listener=new ServerSocket(0,8,InetAddress.getLoopbackAddress());
        final Thread thread;
        volatile List<LobbyMapTransfer.Source> sources;
        volatile boolean closed,cut,corrupt;
        final List<Long> offsets=new ArrayList<>();
        Peer(List<LobbyMapTransfer.Source> sources)throws IOException {
            this.sources=sources;
            thread=new Thread(()->{
                while(!closed)try(Socket socket=listener.accept()) {
                    socket.setSoTimeout(2000);
                    DataInputStream in=new DataInputStream(socket.getInputStream());
                    ByteArrayOutputStream request=new ByteArrayOutputStream();DataOutputStream out=new DataOutputStream(request);
                    out.writeInt(in.readInt());int op=in.readUnsignedByte();out.writeByte(op);
                    if(op==2){
                        out.writeUTF(in.readUTF());byte[] digest=new byte[32];in.readFully(digest);out.write(digest);
                        long offset=in.readLong();offsets.add(offset);out.writeLong(offset);out.writeInt(in.readInt());
                    }
                    OutputStream target=socket.getOutputStream();
                    if(cut&&op==2){
                        cut=false;
                        target=new FilterOutputStream(target){int left=100057;
                            public void write(byte[] b,int offset,int length)throws IOException {
                                int n=Math.min(length,left);out.write(b,offset,n);out.flush();left-=n;
                                if(n<length||left==0)throw new IOException("Injected disconnect");
                            }
                        };
                    }else if(corrupt&&op==2){
                        target=new FilterOutputStream(target){long written;
                            public void write(byte[] b,int offset,int length)throws IOException {
                                byte[] changed=Arrays.copyOfRange(b,offset,offset+length);
                                for(int i=0;i<changed.length;i++)if(written+i==1000)changed[i]^=1;
                                out.write(changed);written+=length;
                            }
                        };
                    }
                    LobbyMapTransfer.serve(new ByteArrayInputStream(request.toByteArray()),target,this.sources);
                }catch(IOException ignored){}
            },"lobby-map-test");thread.start();
        }
        LanMapTransfer.Connect connect(){return ()->{Socket s=new Socket(InetAddress.getLoopbackAddress(),listener.getLocalPort());s.setSoTimeout(3000);return s;};}
        public void close()throws Exception {closed=true;listener.close();thread.join(4000);check(!thread.isAlive(),"peer leaked");}
    }
    public static void main(String[] args)throws Exception {
        Path host=Files.createTempDirectory("lobby-host-"),client=Files.createTempDirectory("lobby-client-");
        try {
            Files.createDirectories(host.resolve("maps"));Files.createDirectories(host.resolve("custom_maps"));
            byte[] blood=map("bloodgulch",false,LanMapTransfer.CHUNK+100000,false);
            Files.write(host.resolve("maps/bloodgulch.map"),blood);
            Files.write(host.resolve("maps/hangemhigh.map"),map("hangemhigh",false,2304,false));
            Files.write(host.resolve("custom_maps/island.map"),map("island",true,2304,true));
            byte[] resource=new byte[16];ByteBuffer.wrap(resource).order(ByteOrder.LITTLE_ENDIAN)
                .putInt(1).putInt(16).putInt(16).putInt(0);
            Files.write(host.resolve("custom_maps/bitmaps.map"),resource);
            LobbyModel.Plan quick=plan("bloodgulch"),playlist=plan("bloodgulch","ce:island","hangemhigh","bloodgulch");
            List<LobbyMapTransfer.Source> sources=LobbyMapTransfer.catalog(host.toFile(),quick,s->{},()->false);
            check(sources.size()==1,"quick match leaked unrelated maps");
            try(Peer peer=new Peer(sources)) {
                peer.cut=true;
                reject(()->LobbyMapTransfer.prepare(client.toFile(),quick,peer.connect(),s->{},()->false),"disconnect accepted");
                Path part=client.resolve("lobby-map-download/current.part");
                check(Files.size(part)==100000&&!Files.exists(client.resolve("maps/bloodgulch.map")),"partial exposed as map");
                peer.offsets.clear();
                LobbyMapTransfer.prepare(client.toFile(),quick,peer.connect(),s->{},()->false);
                check(peer.offsets.get(0)==100000,"transfer did not resume");
                check(Arrays.equals(blood,Files.readAllBytes(client.resolve("maps/bloodgulch.map"))),"download differs");
                peer.offsets.clear();LobbyMapTransfer.prepare(client.toFile(),quick,peer.connect(),s->{},()->false);
                check(peer.offsets.isEmpty(),"matching map downloaded again");
                peer.sources=LobbyMapTransfer.catalog(host.toFile(),playlist,s->{},()->false);
                check(peer.sources.size()==4,"playlist not deduplicated or dependency missing");
                reject(()->LobbyMapTransfer.prepare(client.toFile(),quick,peer.connect(),s->{},()->false),"unrelated map accepted");
                LobbyMapTransfer.prepare(client.toFile(),playlist,peer.connect(),s->{},()->false);
                check(Files.exists(client.resolve("custom_maps/island.map"))&&Files.exists(client.resolve("custom_maps/bitmaps.map"))&&
                    Files.exists(client.resolve("maps/hangemhigh.map")),"later playlist map or dependency missing");
                Path level=client.resolve("custom_maps/island.map"), backup=level.resolveSibling("island.map.previous");
                byte[] original=Files.readAllBytes(level),stale=original.clone();stale[2303]=42;
                Files.write(level,stale);
                peer.offsets.clear();
                reject(()->LobbyMapTransfer.prepare(client.toFile(),playlist,peer.connect(),s->{},()->false,
                    (name,size,shared)->false),"declined replacement allowed launch");
                check(peer.offsets.isEmpty()&&Arrays.equals(stale,Files.readAllBytes(level)),"decline downloaded data");
                LanCustomMapTransfer.Confirm yes=(name,size,shared)->{
                    check(name.equals("island.map")&&!shared&&size==original.length,"wrong lobby map prompt");
                    return true;
                };
                peer.corrupt=true;
                reject(()->LobbyMapTransfer.prepare(client.toFile(),playlist,peer.connect(),s->{},()->false,yes),
                    "corrupt replacement installed");
                check(!Files.exists(backup)&&Arrays.equals(stale,Files.readAllBytes(level)),"corrupt update touched old map");
                peer.corrupt=false;
                AtomicBoolean expired=new AtomicBoolean();
                reject(()->LobbyMapTransfer.prepare(client.toFile(),playlist,peer.connect(),s->{},expired::get,
                    (name,size,shared)->{expired.set(true);return true;}),"expired round used approval");
                check(Arrays.equals(stale,Files.readAllBytes(level)),"canceled replacement touched old map");
                LobbyMapTransfer.prepare(client.toFile(),playlist,peer.connect(),s->{},()->false,yes);
                check(Arrays.equals(original,Files.readAllBytes(level))&&Arrays.equals(stale,Files.readAllBytes(backup)),
                    "lobby replacement or backup incorrect");
                peer.offsets.clear();
                LobbyMapTransfer.prepare(client.toFile(),playlist,peer.connect(),s->{},()->false,
                    (name,size,shared)->{throw new AssertionError("matching files prompted");});
                check(peer.offsets.isEmpty(),"identical playlist downloaded twice");
                Files.delete(client.resolve("maps/hangemhigh.map"));peer.corrupt=true;
                reject(()->LobbyMapTransfer.prepare(client.toFile(),playlist,peer.connect(),s->{},()->false),"corrupt bytes installed");
                check(!Files.exists(client.resolve("maps/hangemhigh.map")),"checksum failure installed map");peer.corrupt=false;
                AtomicBoolean stop=new AtomicBoolean();
                reject(()->LobbyMapTransfer.prepare(client.toFile(),playlist,peer.connect(),s->stop.set(true),stop::get),"cancel ignored");
                LobbyMapTransfer.prepare(client.toFile(),playlist,peer.connect(),s->{},()->false);
                byte[] changed=Files.readAllBytes(client.resolve("maps/hangemhigh.map"));changed[2303]=17;
                Files.write(client.resolve("maps/hangemhigh.map"),changed);
                reject(()->LobbyMapTransfer.prepare(client.toFile(),playlist,peer.connect(),s->{},()->false),"conflict overwritten");
                check(Files.readAllBytes(client.resolve("maps/hangemhigh.map"))[2303]==17,"conflicting file lost");
            }
            byte[] campaign=map("a10",false,4096,false);
            ByteBuffer.wrap(campaign).order(ByteOrder.LITTLE_ENDIAN).putShort(96,(short)0);
            Files.write(host.resolve("maps/a10.map"),campaign);
            MatchWorkshop.Entry mission=new MatchWorkshop.Entry("campaign:a10",MatchWorkshop.Preset.standard("coop"),MatchWorkshop.Bots.ffa(0,1),false);
            LobbyModel.Plan coop=new LobbyModel.Plan("Campaign",false,false,false,List.of(mission));
            List<LobbyMapTransfer.Source> chapter=LobbyMapTransfer.catalog(host.toFile(),coop,s->{},()->false);
            check(chapter.size()==1&&chapter.get(0).file.getName().equals("a10.map"),"campaign catalog selects the original file");
            try(Peer peer=new Peer(chapter)){
                LobbyMapTransfer.prepare(client.toFile(),coop,peer.connect(),s->{},()->false);
                check(Arrays.equals(campaign,Files.readAllBytes(client.resolve("maps/a10.map"))),"campaign transferred through real TCP");
                check(!Files.exists(client.resolve("maps/campaign:a10.map")),"campaign key leaked into filename");
            }
            reject(()->new LobbyMapTransfer.Offer("../../save",2050,new byte[32]),"path traversal allowed");
            reject(()->new LobbyMapTransfer.Offer("resource:save.map",16,new byte[32]),"arbitrary resource allowed");
            Files.delete(host.resolve("custom_maps/bitmaps.map"));
            reject(()->LobbyMapTransfer.catalog(host.toFile(),playlist,s->{},()->false),"missing host dependency allowed");
            LobbyModel model=new LobbyModel("Host",0,playlist);
            LobbyModel.Joined guest=model.join("Guest",0,0);
            LobbyModel.Snapshot ticket=model.beginStart(model.reviewStart(1,new Random(0)),true,1);
            for(long now=10000;now<=60000;now+=10000)model.poll(guest.secret,now);
            check(model.hostSnapshot(60001).round.equals(ticket.round)&&!model.hostSnapshot(60001).released,"long download timed out or launched early");
            check(model.hostSnapshot(90000).round.isEmpty(),"disconnected download never expires");
            LobbyModel bounded=new LobbyModel("Host",0,playlist);
            LobbyModel.Joined live=bounded.join("Guest",0,0);
            bounded.beginStart(bounded.reviewStart(1,new Random(0)),true,1);
            for(long now=10000;now<=LobbyModel.MAP_PREPARE_TIMEOUT_MS;now+=10000)bounded.poll(live.secret,now);
            check(bounded.hostSnapshot(LobbyModel.MAP_PREPARE_TIMEOUT_MS+2).round.isEmpty(),"preparation has no total limit");
        }finally {
            for(Path root:Arrays.asList(host,client))try(java.util.stream.Stream<Path> paths=Files.walk(root)) {
                for(Path p:(Iterable<Path>)paths.sorted(Comparator.reverseOrder())::iterator)Files.delete(p);
            }
        }
        System.out.println("Lobby map transfer: "+checks+" checks passed");
    }
}
