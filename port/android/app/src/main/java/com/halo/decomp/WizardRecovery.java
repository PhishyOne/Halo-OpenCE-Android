package com.halo.decomp;

import java.io.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.*;
import java.util.zip.InflaterInputStream;

/** Offline recovery of the player's existing Xbox Wizard, with independent
 * identity from the scenario tag and local metadata for headerless data. */
final class WizardRecovery {
    private static final String MAP = "wizard.map";
    private static final int HEADER = 2048, LIMIT = 0x02f00000;
    private static final long TAG_BASE = 0x803A6000L;
    private static final String PATH = "levels\\test\\wizard\\wizard";
    private WizardRecovery() {}

    private static long word(byte[] b, int p) {
        return (b[p] & 255L) | (b[p+1] & 255L) << 8 |
            (b[p+2] & 255L) << 16 | (b[p+3] & 255L) << 24;
    }
    private static boolean text(byte[] b, int p, String s) {
        if (p < 0 || p > b.length - s.length()) return false;
        for (int i = 0; i < s.length(); i++) if (b[p+i] != s.charAt(i)) return false;
        return true;
    }
    private static void require(boolean condition, String reason) throws IOException {
        if (!condition) throw new IOException(reason);
    }
    private static boolean regular(File f) {
        return !Files.isSymbolicLink(f.toPath()) && f.isFile();
    }

    private static int offset(long address, int bytes, int length) throws IOException {
        long value = address - TAG_BASE;
        require(value >= 36 && value <= length - bytes, "Invalid Xbox tag address.");
        return (int)value;
    }
    private static void verifyScenario(File candidate, byte[] header) throws IOException {
        // validate() already checked tag bounds and the complete zlib stream.
        int size = (int)word(header, 20);
        int tag = (int)word(header, 16);
        boolean raw = candidate.length() == word(header, 8);
        try (FileInputStream file = new FileInputStream(candidate)) {
            file.getChannel().position(HEADER);
            try (DataInputStream data = new DataInputStream(raw ? file : new InflaterInputStream(file))) {
                int left = tag - HEADER;
                while (left > 0) {
                    int count = data.skipBytes(left);
                    require(count > 0, "Incomplete map body.");
                    left -= count;
                }
                byte[] tags = new byte[size];
                data.readFully(tags);
                int count = (int)word(tags, 12);
                int table = offset(word(tags, 0), count * 32, size);
                long id = word(tags, 4);
                int index = (int)(id & 65535);
                require(index < count, "Invalid scenario index.");
                int scenario = table + 32 * index;
                require(text(tags, scenario, "rncs") && word(tags, scenario+12) == id,
                    "Invalid scenario tag.");
                int name = offset(word(tags, scenario+16), PATH.length()+1, size);
                require(tags[name+PATH.length()] == 0 &&
                    PATH.equalsIgnoreCase(new String(tags, name, PATH.length(), StandardCharsets.US_ASCII)),
                    "The internal scenario is not Wizard.");
                offset(word(tags, scenario+20), 1, size);
                for (int i = 0; i < count; i++) {
                    long base = word(tags, table + i * 32 + 20);
                    require(base == 0 || (base >= TAG_BASE && base < TAG_BASE + 0x1600000),
                        "Invalid tag data pointer.");
                }
            }
        }
    }

    private static int headerStart(byte[] prefix) throws IOException {
        // Permit a small unwanted prefix. Require an actual Xbox header and
        // the original name even if one of its redundant fields is damaged.
        for (int p = 0; p <= prefix.length - HEADER; p++) {
            if (!text(prefix, p + 32, "wizard\0") && !text(prefix, p + 32, "Wizard\0")) continue;
            boolean head = text(prefix, p, "daeh"), foot = text(prefix, p+2044, "toof");
            long version = word(prefix, p+4);
            if (version == 5) return p;
            if (head && foot && (version == 0 || version == 0xffffffffL)) return p;
            if (head && foot && (version == 7 || version == 609))
                throw new IOException("This is a PC map, not an Xbox map.");
        }
        boolean blank = true;
        for (int i=0; i<HEADER; i++) if (prefix[i]!=0) { blank=false; break; }
        if (blank) throw new IOException("The first 2 KB are blank.");
        if (text(prefix,0,"PK\003\004")) throw new IOException("The file is a ZIP archive.");
        throw new IOException("No recognizable Xbox Wizard header.");
    }

    private static String stage(File source, boolean slot, File temp) throws IOException {
        long length = source.length();
        require(length > HEADER && length <= LIMIT + 65536, "File is empty, truncated or oversized.");
        byte[] header;
        int start;
        try (RandomAccessFile input = new RandomAccessFile(source, "r")) {
            byte[] prefix = new byte[(int)Math.min(length, 65536 + HEADER)];
            input.readFully(prefix);
            start = headerStart(prefix);
            header = Arrays.copyOfRange(prefix, start, start + HEADER);
            long decoded = word(header, 8);
            require(decoded > HEADER && decoded < LIMIT, "Invalid declared map length.");
            long bytes = (slot ? decoded : length - start) - HEADER;
            require(bytes > 0 && bytes <= length-start-HEADER && bytes <= decoded-HEADER,
                "Incomplete or inconsistent map length.");
            // Never change a source file. Only the two constants and a blank
            // version field can be repaired on this temporary copy.
            System.arraycopy("daeh".getBytes(StandardCharsets.US_ASCII),0,header,0,4);
            System.arraycopy("toof".getBytes(StandardCharsets.US_ASCII),0,header,2044,4);
            header[4] = 5;
            header[5] = header[6] = header[7] = 0;
            input.seek(start + HEADER);
            try (OutputStream out = new FileOutputStream(temp)) {
                out.write(header);
                byte[] buffer = new byte[65536];
                while (bytes > 0) {
                    int n = (int)Math.min(buffer.length, bytes);
                    input.readFully(buffer, 0, n);
                    out.write(buffer, 0, n);
                    bytes -= n;
                }
            }
        }
        SidewinderRepair.validate(temp, MAP);
        verifyScenario(temp, header);
        return slot ? "local game cache" : source.getName().equals(MAP) ?
            "installed map data" : "local backup";
    }

    // Headerless recovery never downloads assets. The envelope uses a local
    // cache key, not the unknown original DVD checksum. The engine's network
    // tag checksum is inside the body and is never edited.
    private static final int TAG_MAX = 0x1600000;
    private static void put(byte[] b, int p, long value) {
        for (int i=0;i<4;i++) b[p+i]=(byte)(value >>> (8*i));
    }
    private static void label(byte[] b, int p, String value) {
        byte[] ascii=value.getBytes(StandardCharsets.US_ASCII);
        System.arraycopy(ascii,0,b,p,ascii.length);
    }
    private static String localBuild(File maps) throws IOException {
        Map<String,Integer> versions=new HashMap<>();
        int votes=0;
        for (LauncherMatch.MapChoice choice : LauncherMatch.STOCK) {
            String name=choice.id+".map";
            File file=new File(maps,name);
            if (MAP.equals(name)||!regular(file)||file.length()<=HEADER) continue;
            byte[] h=new byte[HEADER];
            try (DataInputStream input=new DataInputStream(new FileInputStream(file))) {
                input.readFully(h);
                if (!name.equals(SidewinderRepair.detect(h)) || (word(h,96)&65535)!=1) continue;
            } catch (IOException unreadable) { continue; }
            String build=new String(h,64,13,StandardCharsets.US_ASCII);
            if (h[77]!=0 || !Arrays.asList("01.01.14.2342","01.10.12.2276","01.08.15.1749").contains(build)) continue;
            versions.put(build,versions.getOrDefault(build,0)+1);
            votes++;
        }
        for (Map.Entry<String,Integer> entry:versions.entrySet())
            if (entry.getValue()>=2 && entry.getValue()*2>votes) return entry.getKey();
        throw new IOException("Cannot establish a matching local Xbox build.");
    }

    // The engine reads the scenario's BSP block at +0x5a4. Check actual
    // geometry and the linked tag, not just a string somewhere in the file.
    private static void checkGeometry(RandomAccessFile f, int tag, int size) throws IOException {
        byte[] h=new byte[36];
        f.seek(tag); f.readFully(h);
        long count=word(h,12);
        require(count>0 && count<=65535, "Invalid tag count.");
        int table=offset(word(h,0),(int)count*32,size);
        int sc=(int)(word(h,4)&65535);
        require(sc<count,"Invalid scenario index.");
        byte[] entry=new byte[32];
        f.seek(tag+table+32L*sc); f.readFully(entry);
        require(text(entry,0,"rncs") && word(entry,12)==word(h,4),"Missing scenario tag.");
        int scenario=offset(word(entry,20),0x5b0,size);
        f.seek(tag+scenario+0x3c);
        require(f.readUnsignedByte()==1 && f.readUnsignedByte()==0,"Not a multiplayer scenario.");
        f.seek(tag+scenario+0x5a4);
        byte[] block=new byte[12]; f.readFully(block);
        long number=word(block,0);
        require(number>=1 && number<=32,"No valid level geometry.");
        int refs=offset(word(block,4),(int)number*32,size);
        byte[] ref=new byte[32], bsp=new byte[24];
        for (int i=0;i<number;i++) {
            f.seek(tag+refs+32L*i); f.readFully(ref);
            long at=word(ref,0), length=word(ref,4), addr=word(ref,8);
            long index=word(ref,28)&65535;
            require(at>=HEADER && length>=24 && at+length<=tag && index<count &&
                addr>=TAG_BASE+size && addr+((length+511)&~511L)<=TAG_BASE+TAG_MAX,
                "Level geometry is incomplete.");
            f.seek(tag+table+32L*index); f.readFully(entry);
            require(text(entry,0,"psbs") && word(entry,12)==word(ref,28),"Geometry tag mismatch.");
            f.seek(at); f.readFully(bsp);
            require(text(bsp,20,"psbs") && word(bsp,0)>=addr && word(bsp,0)<addr+length,
                "Geometry header missing.");
            for (int p : new int[]{4,12}) {
                long n=word(bsp,p), start=word(bsp,p+4);
                require(n==0 || (start>=addr && start+12*n<=addr+length),"Invalid geometry buffer.");
            }
        }
    }

    private static int findTags(RandomAccessFile f,int size) throws IOException {
        int found=-1;
        byte[] window=new byte[65536];
        for (int pos=Math.max(HEADER,(size-TAG_MAX+511)&~511);pos<size;pos+=window.length) {
            int n=Math.min(size-pos,window.length);
            f.seek(pos); f.readFully(window,0,n);
            for (int i=0;i+36<=n;i+=512) {
                if (!text(window,i+32,"sgat")) continue;
                int at=pos+i;
                try { checkGeometry(f,at,size-at); }
                catch (IOException invalid) { continue; }
                require(found<0,"More than one possible tag section.");
                found=at;
            }
        }
        require(found>=0,"No intact Xbox scenario and geometry found.");
        return found;
    }

    private static boolean blankHeader(File file) throws IOException {
        if(file.length()<HEADER) return false;
        try(DataInputStream in=new DataInputStream(new FileInputStream(file))) {
            byte[] h=new byte[HEADER]; in.readFully(h);
            for(byte value:h) if(value!=0) return false;
            return true;
        }
    }

    private static String rebuild(File maps, File source, boolean slot, File temp) throws IOException {
        long length=source.length();
        require(length>HEADER && length<=LIMIT,"Invalid file length.");
        boolean compressed;
        java.util.zip.CRC32 identity=new java.util.zip.CRC32();
        byte[] buffer=new byte[65536];
        byte[] h=new byte[HEADER];
        try (RandomAccessFile input=new RandomAccessFile(source,"r");
             RandomAccessFile out=new RandomAccessFile(temp,"rw")) {
            input.seek(HEADER);
            int a=input.read(), b=input.read();
            compressed=!slot && (a&15)==8 && (a>>>4)<=7 && b>=0 && ((a<<8)+b)%31==0;
            input.seek(HEADER);
            out.setLength(0); out.write(h);
            if (compressed) {
                java.util.zip.Inflater decoder=new java.util.zip.Inflater();
                byte[] zipped=new byte[65536];
                try {
                    while (!decoder.finished()) {
                        if (decoder.needsInput()) {
                            int n=input.read(zipped);
                            require(n>0,"The compressed body is truncated.");
                            decoder.setInput(zipped,0,n);
                        }
                        int n=decoder.inflate(buffer);
                        require(n>0 || decoder.finished() || decoder.needsInput(), "Invalid compressed body.");
                        require(out.getFilePointer()+n<LIMIT,"Expanded map is too large.");
                        out.write(buffer,0,n);identity.update(buffer,0,n);
                    }
                } catch (java.util.zip.DataFormatException corrupt) {
                    throw new IOException("Compressed map data failed integrity checks.");
                } finally { decoder.end(); }
            } else {
                // v125 could invalidate only the 2 KiB metadata in a fixed-size
                // multiplayer cache. Skip zero padding after the last sector.
                int last=0, first=-1;
                for (int n;(n=input.read(buffer))>0;) {
                    int pos=(int)input.getFilePointer()-n;
                    if(first<0) for(int i=0;i<n;i++) if(buffer[i]!=0){ first=pos+i;break; }
                    for(int i=n-1;i>=0;i--) if(buffer[i]!=0){last=pos+i+1;break;}
                }
                require(first>=0,"The entire file is blank.");
                long end=slot ? ((last+2047L)&~2047L) : length;
                require(end<=length && end<LIMIT,"Unknown expanded map boundary.");
                input.seek(HEADER);
                while(input.getFilePointer()<end) {
                    int n=(int)Math.min(buffer.length,end-input.getFilePointer());
                    input.readFully(buffer,0,n); out.write(buffer,0,n);identity.update(buffer,0,n);
                }
            }
            int size=(int)out.length();
            require(size>HEADER && size<LIMIT && size%512==0,"Invalid expanded map length.");
            int tag=findTags(out,size);
            label(h,0,"daeh"); put(h,4,5); put(h,8,size);put(h,16,tag);put(h,20,size-tag);
            label(h,32,"wizard");label(h,64,localBuild(maps));put(h,96,1);
            put(h,100,identity.getValue());label(h,2044,"toof");
            out.seek(0);out.write(h);
            if (compressed && length<size) {
                // Preserve the player's original compressed stream and padding.
                input.seek(HEADER);
                for(int n;(n=input.read(buffer))>0;) out.write(buffer,0,n);
                out.setLength(length);
            }
        }
        SidewinderRepair.validate(temp,MAP);
        verifyScenario(temp,h);
        return (slot ? "cached Wizard geometry" : compressed ? "verified compressed data" : "expanded map data") +
            " (rebuilt header)";
    }

    static synchronized String recover(File root) throws IOException {
        require(root != null, "Missing game storage.");
        File maps = new File(root,"maps"), save = new File(root,"save"), z = new File(save,"z");
        require(!Files.isSymbolicLink(maps.toPath()) && maps.isDirectory(), "Unavailable maps folder.");
        File target = new File(maps, MAP);
        require(!Files.isSymbolicLink(target.toPath()) && (!target.exists() || target.isFile()),
            "Unsafe Wizard storage.");
        try {
            SidewinderRepair.validate(target, MAP);
            return "Wizard already passes. Nothing changed.";
        } catch (IOException broken) { /* continue */ }
        List<File> candidates = new ArrayList<>();
        for (int i=8; i>=1; i--) candidates.add(new File(maps, MAP+".previous"+(i==1?"":"."+i)));
        candidates.add(new File(maps, MAP+".replaced"));
        candidates.add(target);
        if (!Files.isSymbolicLink(save.toPath()) && !Files.isSymbolicLink(z.toPath())) {
            for (int i=3; i<6; i++) candidates.add(new File(z, "cache00"+i+".map"));
        }
        File temp = Files.createTempFile(maps.toPath(), "wizard-recover-", ".pending").toFile();
        String reason = "No installed Wizard file.";
        try {
            for (File source : candidates) {
                if (!regular(source)) continue;
                String origin;
                try {
                    boolean slot = source.getParentFile().equals(z);
                    try {
                        origin = stage(source, slot, temp);
                    } catch (IOException missing) {
                        if (!blankHeader(source)) throw missing;
                        origin = rebuild(maps, source, slot, temp);
                    }
                } catch (IOException invalid) {
                    if (source.equals(target)) reason = invalid.getMessage();
                    continue;
                }
                try (InputStream in = new FileInputStream(temp)) {
                    SidewinderRepair.Result result = SidewinderRepair.install(in, root, MAP, true, null);
                    return "Recovered Wizard from " + origin + "." +
                        (result.backedUpOriginal ? " Earlier file backed up." : "");
                }
            }
            throw new IOException("Wizard unchanged. " + reason + " No verified local copy found.");
        } finally { temp.delete(); }
    }
}
