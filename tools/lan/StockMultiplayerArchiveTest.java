package com.halo.decomp;
import java.io.*;
import java.nio.file.*;
import java.nio.charset.StandardCharsets;
import java.util.*;
import java.util.zip.*;

public final class StockMultiplayerArchiveTest {
    static int checks;
    static void check(boolean value) { checks++;if(!value)throw new AssertionError("check "+checks); }
    static byte[] map(String name) {
        byte[] b=new byte[2050];
        System.arraycopy("daeh".getBytes(StandardCharsets.US_ASCII),0,b,0,4);b[4]=5;
        System.arraycopy("toof".getBytes(StandardCharsets.US_ASCII),0,b,2044,4);
        byte[] id=name.replace(".map","").getBytes(StandardCharsets.US_ASCII);
        System.arraycopy(id,0,b,32,id.length);b[2048]=42;b[2049]=11;return b;
    }
    static Map<String,byte[]> entries(byte[] bytes) throws Exception {
        Map<String,byte[]> out=new HashMap<>();
        try(ZipInputStream zip=new ZipInputStream(new ByteArrayInputStream(bytes))) {
            ZipEntry entry;
            while((entry=zip.getNextEntry())!=null)out.put(entry.getName(),zip.readAllBytes());
        }
        return out;
    }
    static void refused(Path root) throws Exception {
        ByteArrayOutputStream out=new ByteArrayOutputStream();
        try { StockMultiplayerArchive.export(root.toFile(),out,null);throw new AssertionError("accepted"); }
        catch(IOException expected) { check(out.size()==0); }
    }
    public static void main(String[] args) throws Exception {
        Path root=Files.createTempDirectory("halo-stock-export-");
        try {
            Path maps=Files.createDirectory(root.resolve("maps"));
            Map<String,byte[]> originals=new HashMap<>();
            for(LauncherMatch.MapChoice choice:LauncherMatch.STOCK)originals.put(choice.id+".map",map(choice.id));
            originals.put("ui.map",map("ui"));check(originals.size()==14);
            for(Map.Entry<String,byte[]> e:originals.entrySet())Files.write(maps.resolve(e.getKey()),e.getValue());
            Files.writeString(root.resolve("config.toml"),"PRIVATE CONFIG");
            Files.writeString(maps.resolve("a10.map"),"PRIVATE CAMPAIGN");
            Files.createDirectory(root.resolve("custom_maps"));
            Files.writeString(root.resolve("custom_maps/custom.map"),"PRIVATE CUSTOM");
            ByteArrayOutputStream out=new ByteArrayOutputStream();
            StockMultiplayerArchive.Report report=StockMultiplayerArchive.export(root.toFile(),out,null);
            check(report.files==14&&report.total==14&&report.bytes==14*2050);
            Map<String,byte[]> exported=entries(out.toByteArray());check(exported.size()==15);
            for(Map.Entry<String,byte[]> e:originals.entrySet()) {
                check(Arrays.equals(e.getValue(),exported.get("maps/"+e.getKey())));
                check(Arrays.equals(e.getValue(),Files.readAllBytes(maps.resolve(e.getKey()))));
            }
            String inventory=new String(exported.get("STOCK-MULTIPLAYER-INVENTORY.txt"),StandardCharsets.UTF_8);
            check(inventory.contains("Native gameplay verification is still required"));
            check(!new String(out.toByteArray(),StandardCharsets.ISO_8859_1).contains("PRIVATE"));
            check(inventory.contains("COPIED|bloodgulch.map|2050|"));
            Files.delete(maps.resolve("bloodgulch.map"));
            Files.createSymbolicLink(maps.resolve("bloodgulch.map"),root.resolve("config.toml"));
            Files.write(maps.resolve("beavercreek.map"),map("wrong_identity"));
            out=new ByteArrayOutputStream();
            report=StockMultiplayerArchive.export(root.toFile(),out,null);check(report.files==12);
            exported=entries(out.toByteArray());check(!exported.containsKey("maps/bloodgulch.map"));
            check(!exported.containsKey("maps/beavercreek.map"));
            check(Files.isSymbolicLink(maps.resolve("bloodgulch.map")));
            Path bad=Files.createDirectory(root.resolve("bad"));
            Files.createSymbolicLink(bad.resolve("maps"),maps);refused(bad);
            Path large=Files.createDirectory(root.resolve("large"));Path largeMaps=Files.createDirectory(large.resolve("maps"));
            for(String name:originals.keySet()) {
                Path file=largeMaps.resolve(name);Files.write(file,originals.get(name));
                try(RandomAccessFile sparse=new RandomAccessFile(file.toFile(),"rw")) { sparse.setLength(40L*1024*1024); }
            }
            refused(large); // aggregate cap checked before any ZIP bytes are written
            System.out.println("StockMultiplayerArchiveTest PASS ("+checks+" checks)");
        } finally {
            try(java.util.stream.Stream<Path> files=Files.walk(root)) {
                files.sorted(Comparator.reverseOrder()).forEach(p->{try{Files.delete(p);}catch(IOException e){throw new UncheckedIOException(e);}});
            }
        }
    }
}
