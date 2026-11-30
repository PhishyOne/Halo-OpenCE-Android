package com.halo.decomp;

import java.io.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.ArrayList;
import java.util.List;
import java.util.zip.ZipEntry;
import java.util.zip.ZipOutputStream;

/** Read-only export of the original multiplayer caches for native map testing.
 * Header identity is checked here; gameplay and full cache validation belong
 * to the native tests. Never exports saves, configuration or custom maps. */
final class StockMultiplayerArchive {
    static final long MAX_FILE = 256L * 1024 * 1024;
    static final long MAX_TOTAL = 512L * 1024 * 1024;
    interface Progress { void current(String name, int index, int total); }
    static final class Report {
        final int files, total;
        final long bytes;
        Report(int files, int total, long bytes) {
            this.files=files; this.total=total; this.bytes=bytes;
        }
    }
    private static final class Source {
        final File file;
        final long length, modified;
        Source(File file) { this.file=file; length=file.length(); modified=file.lastModified(); }
    }
    private StockMultiplayerArchive() { }
    private static long u32(byte[] b, int offset) {
        long n=0;
        for(int i=0;i<4;i++) n|=(long)(b[offset+i]&255)<<(8*i);
        return n;
    }
    private static boolean ascii(byte[] b, int offset, String text) {
        for(int i=0;i<text.length();i++) if(b[offset+i]!=(byte)text.charAt(i)) return false;
        return true;
    }
    private static Source checked(File maps, String name) throws IOException {
        File file=new File(maps,name);
        if(!Files.isRegularFile(file.toPath(), LinkOption.NOFOLLOW_LINKS))
            throw new IOException("Missing or non-regular map");
        if(file.length()<2050 || file.length()>MAX_FILE)
            throw new IOException("Unsupported map size");
        byte[] header=new byte[2048];
        try(DataInputStream in=new DataInputStream(Files.newInputStream(file.toPath(), LinkOption.NOFOLLOW_LINKS))) {
            in.readFully(header);
        }
        if(!ascii(header,0,"daeh") || !ascii(header,2044,"toof") || u32(header,4)!=5)
            throw new IOException("Not an original Xbox cache");
        int end=32;
        while(end<64 && header[end]!=0)end++;
        String internal=new String(header,32,end-32,StandardCharsets.US_ASCII);
        if(!name.equalsIgnoreCase(internal+".map"))throw new IOException("Map identity mismatch");
        return new Source(file);
    }
    static Report export(File root, OutputStream destination, Progress progress) throws IOException {
        if(root==null || destination==null)throw new IOException("Missing export source or destination");
        File maps=new File(root,"maps");
        if(!maps.isDirectory() || Files.isSymbolicLink(maps.toPath()))
            throw new IOException("Original maps folder unavailable");
        StringBuilder manifest=new StringBuilder("HALO STOCK MULTIPLAYER EXPORT V1\n"
            +"Header identity and copied SHA-256 only. Native gameplay verification is still required.\n"
            +"No saves, configuration, credentials or custom maps included.\n");
        List<Source> sources=new ArrayList<>();
        int total=LauncherMatch.STOCK.length+1;
        long bytes=0;
        for(int i=0;i<total;i++) {
            String name=i==LauncherMatch.STOCK.length?"ui.map":LauncherMatch.STOCK[i].id+".map";
            if(progress!=null)progress.current(name,i+1,total);
            try {
                Source source=checked(maps,name);
                sources.add(source); bytes+=source.length;
            } catch(IOException invalid) {
                manifest.append("SKIPPED|").append(name).append('|').append(invalid.getMessage()).append('\n');
            }
        }
        if(sources.isEmpty())throw new IOException("No original multiplayer maps passed header checks");
        if(bytes>MAX_TOTAL)throw new IOException("Stock map export exceeds 512 MiB");
        byte[] buffer=new byte[65536];
        try(ZipOutputStream zip=new ZipOutputStream(new BufferedOutputStream(destination),StandardCharsets.UTF_8)) {
            zip.setLevel(0); // Xbox caches are already compressed.
            int copiedFiles=0;
            for(Source source:sources) {
                if(progress!=null)progress.current(source.file.getName(),++copiedFiles,sources.size());
                MessageDigest hash;
                try { hash=MessageDigest.getInstance("SHA-256"); }
                catch(NoSuchAlgorithmException missing) { throw new IOException("SHA-256 unavailable",missing); }
                ZipEntry entry=new ZipEntry("maps/"+source.file.getName()); entry.setTime(0);
                zip.putNextEntry(entry);
                long copied=0;
                try(InputStream in=Files.newInputStream(source.file.toPath(),LinkOption.NOFOLLOW_LINKS)) {
                    int count;
                    while((count=in.read(buffer))!=-1) {
                        copied+=count;
                        if(copied>source.length)throw new IOException("Map changed during export");
                        zip.write(buffer,0,count);hash.update(buffer,0,count);
                    }
                }
                if(copied!=source.length || source.file.lastModified()!=source.modified)
                    throw new IOException("Map changed during export");
                zip.closeEntry();
                StringBuilder hex=new StringBuilder();
                for(byte value:hash.digest())hex.append(String.format(java.util.Locale.ROOT,"%02x",value&255));
                manifest.append("COPIED|").append(source.file.getName()).append('|').append(copied)
                    .append('|').append(hex).append('\n');
            }
            zip.putNextEntry(new ZipEntry("STOCK-MULTIPLAYER-INVENTORY.txt"));
            zip.write(manifest.toString().getBytes(StandardCharsets.UTF_8));zip.closeEntry();
        }
        return new Report(sources.size(),total,bytes);
    }
}
