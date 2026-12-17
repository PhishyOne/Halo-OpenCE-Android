package com.halo.decomp;

import java.io.*;
import java.nio.*;
import java.nio.file.*;
import java.nio.charset.StandardCharsets;
import java.util.*;
import java.util.zip.DeflaterOutputStream;

public final class WizardRecoveryTest {
    static int checks;
    static void check(boolean pass) { checks++; if (!pass) throw new AssertionError("check " + checks); }
    static void label(byte[] b,int at,String s) {
        byte[] v=s.getBytes(StandardCharsets.US_ASCII);
        System.arraycopy(v,0,b,at,v.length);
    }
    static byte[] fixture(boolean expanded, boolean wrong) throws IOException {
        byte[] b=new byte[512*1024];
        int tag=250000, base=0x803a6000;
        ByteBuffer w=ByteBuffer.wrap(b).order(ByteOrder.LITTLE_ENDIAN);
        w.putInt(4,5).putInt(8,b.length).putInt(16,tag).putInt(20,2048).putInt(96,1);
        label(b,0,"daeh");label(b,2044,"toof");label(b,32,"wizard");label(b,64,"01.01.14.2342");
        w.putInt(tag,base+36).putInt(tag+4,0x12340000).putInt(tag+12,1);
        label(b,tag+32,"sgat");label(b,tag+36,"rncs");
        w.putInt(tag+48,0x12340000).putInt(tag+52,base+100).putInt(tag+56,base+512);
        label(b,tag+100,wrong?"levels\\test\\ratrace\\ratrace":"levels\\test\\wizard\\wizard");
        if(expanded) return b;
        ByteArrayOutputStream out=new ByteArrayOutputStream();out.write(b,0,2048);
        try(DeflaterOutputStream d=new DeflaterOutputStream(out)){d.write(b,2048,b.length-2048);}
        return out.toByteArray();
    }
    static void reject(Path root,byte[] bytes)throws Exception{
        Path file=root.resolve("maps/wizard.map");Files.write(file,bytes);
        try { WizardRecovery.recover(root.toFile());throw new AssertionError("unsafe replacement"); }
        catch(IOException expected) { check(expected.getMessage().contains("unchanged")); }
        check(Arrays.equals(bytes,Files.readAllBytes(file)));
        check(!Files.exists(root.resolve("maps/wizard.map.previous")));
    }
    public static void main(String[] args)throws Exception {
        Path root=Files.createTempDirectory("wizard-offline");
        try {
            Path maps=Files.createDirectory(root.resolve("maps")), file=maps.resolve("wizard.map");
            Path z=Files.createDirectories(root.resolve("save/z")),slot=z.resolve("cache003.map");
            Path old=maps.resolve("wizard.map.previous");
            byte[] valid=fixture(false,false), raw=fixture(true,false);
            Files.write(z.resolve("checkpoint.sav"),new byte[]{12,34});
            for (int pos : new int[]{0,4,2047}) {
                byte[] b=valid.clone();b[pos]=0; Files.write(file,b);
                WizardRecovery.recover(root.toFile());
                check(Arrays.equals(Files.readAllBytes(file),valid));
                check(Arrays.equals(Files.readAllBytes(old),b));Files.delete(old);
            }
            byte[] markers=valid.clone();markers[0]=0;markers[2044]=0;
            Files.write(file,markers);
            WizardRecovery.recover(root.toFile());
            check(Arrays.equals(valid,Files.readAllBytes(file)));Files.delete(old);
            byte[] prefixed=new byte[valid.length+2048];System.arraycopy(valid,0,prefixed,2048,valid.length);
            Files.write(file,prefixed);WizardRecovery.recover(root.toFile());
            check(Arrays.equals(Files.readAllBytes(file),valid));Files.delete(old);
            check(WizardRecovery.recover(root.toFile()).contains("already passes"));
            byte[] bad=fixture(false,true);bad[0]=0;reject(root,bad);
            bad=valid.clone();bad[4]=7;reject(root,bad);
            bad=valid.clone();bad[0]=0;bad[bad.length-1]^=1;reject(root,bad);
            reject(root,new byte[5000]);reject(root,Arrays.copyOf(valid,1024));
            bad=raw.clone();bad[0]=0;bad[250000+55]=0;reject(root,bad);
            Files.write(slot,Arrays.copyOf(raw,raw.length+1024));
            SidewinderRepair.invalidateCache(root.toFile(),null);
            check(Files.readAllBytes(slot)[0]=='d');
            check(WizardRecovery.recover(root.toFile()).contains("game cache"));
            check(Arrays.equals(raw,Files.readAllBytes(file)));Files.delete(old);
            Files.write(old,valid);Files.write(file,new byte[4096]);
            check(WizardRecovery.recover(root.toFile()).contains("local backup"));
            check(Arrays.equals(valid,Files.readAllBytes(old)) && Arrays.equals(valid,Files.readAllBytes(file)));
            check(Files.size(maps.resolve("wizard.map.previous.2"))==4096);
            check(Arrays.equals(Files.readAllBytes(z.resolve("checkpoint.sav")),new byte[]{12,34}));
            Files.delete(file);Files.delete(old);Files.createSymbolicLink(old,z.resolve("checkpoint.sav"));
            reject(root,new byte[4096],old);
            try(var all=Files.list(maps)){check(all.noneMatch(p->p.toString().endsWith(".pending")));}
            System.out.println("Wizard local recovery PASS "+checks);
        } finally {
            try(var all=Files.walk(root)){for(Path p:all.sorted(Comparator.reverseOrder()).toList())Files.deleteIfExists(p);}
        }
    }
    private static void reject(Path root,byte[] bytes,Path linked)throws Exception {
        Files.write(root.resolve("maps/wizard.map"),bytes);
        try { WizardRecovery.recover(root.toFile()); throw new AssertionError("linked backup"); }
        catch(IOException expected) { check(Files.isSymbolicLink(linked)); }
    }
}
