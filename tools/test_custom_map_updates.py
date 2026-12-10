"""Exercise the production Java importer and one-time Royale retirement."""
from pathlib import Path
import os, shutil, subprocess, tempfile, unittest
ROOT=Path(__file__).resolve().parents[1]
JAVA=ROOT/'port/android/app/src/main/java'
HARNESS=r'''
package com.halo.decomp;
import java.io.*;import java.nio.file.*;import java.util.*;import java.util.zip.*;
public class MapUpdatesTest {
 static int checks;
 static void ok(boolean value,String label){checks++;if(!value)throw new AssertionError(label);}
 static byte[] map(String name,int value){
  byte[] b=new byte[4096];b[0]='d';b[1]='a';b[2]='e';b[3]='h';b[4]=97;b[5]=2;
  b[0x10]=0;b[0x11]=8;b[0x14]=40;b[0x60]=1;
  byte[] n=name.getBytes(java.nio.charset.StandardCharsets.US_ASCII);System.arraycopy(n,0,b,0x20,n.length);
  b[0x7fc]='t';b[0x7fd]='o';b[0x7fe]='o';b[0x7ff]='f';b[4095]=(byte)value;return b;
 }
 static void failed(RunnableIO action,String label)throws Exception{try{action.run();throw new AssertionError(label);}catch(IOException expected){checks++;}}
 interface RunnableIO{void run()throws Exception;}
 static byte[] zip(String name,byte[] bytes)throws Exception{
  ByteArrayOutputStream b=new ByteArrayOutputStream();try(ZipOutputStream out=new ZipOutputStream(b)){
   ZipEntry e=new ZipEntry(name);e.setMethod(ZipEntry.STORED);e.setSize(bytes.length);CRC32 crc=new CRC32();crc.update(bytes);e.setCrc(crc.getValue());out.putNextEntry(e);out.write(bytes);out.closeEntry();
  }return b.toByteArray();
 }
 public static void main(String[] args)throws Exception{
  Path root=Paths.get(args[0]);Files.createDirectories(root);File r=root.toFile();String name="bloodgulch_basement.map";
  byte[] old=map("bloodgulch_basement",1),next=map("bloodgulch_basement",2);
  Path installed=root.resolve("custom_maps/"+name),previous=installed.resolveSibling(name+".previous");
  CustomMapImporter.install(new ByteArrayInputStream(old),r,name);
  failed(()->CustomMapImporter.install(new ByteArrayInputStream(next),r,name),"default/network overwrite");
  failed(()->CustomMapImporter.install(new ByteArrayInputStream(new byte[4096]),r,name,true),"invalid replacement");
  ok(Arrays.equals(Files.readAllBytes(installed),old),"invalid input retained current");
  ok(!Files.exists(previous),"invalid input created no backup");
  String report=UnifiedMapImport.install(new ByteArrayInputStream(zip(name,next)),r,"pack.zip",null);
  ok(report.contains("updated"),"ZIP update reported");ok(Arrays.equals(Files.readAllBytes(installed),next),"ZIP installed bytes");
  ok(Arrays.equals(Files.readAllBytes(previous),old),"old bytes backed up");
  byte[] corrupt=zip(name,old);int dataAt=30+(corrupt[26]&255)+256*(corrupt[27]&255)+(corrupt[28]&255)+256*(corrupt[29]&255);corrupt[dataAt+4095]^=1;
  report=UnifiedMapImport.install(new ByteArrayInputStream(corrupt),r,"bad.zip",null);
  ok(report.contains("FAIL"),"CRC failure reported");ok(Arrays.equals(Files.readAllBytes(installed),next),"bad CRC retained current");ok(Arrays.equals(Files.readAllBytes(previous),old),"bad CRC retained backup");
  CustomMapImporter.install(new ByteArrayInputStream(old),r,name,true);
  ok(Arrays.equals(Files.readAllBytes(previous),next),"one backup rotates");
  Files.delete(installed);CustomMapImporter.install(new ByteArrayInputStream(next),r,name,true);
  ok(Arrays.equals(Files.readAllBytes(installed),next),"interrupted update recovered");ok(Arrays.equals(Files.readAllBytes(previous),next),"interrupted backup retained");
  Files.delete(previous);Files.createDirectory(previous);
  failed(()->CustomMapImporter.install(new ByteArrayInputStream(old),r,name,true),"backup directory rejected");ok(Arrays.equals(Files.readAllBytes(installed),next),"backup conflict retained current");Files.delete(previous);
  Path outside=root.resolve("outside");Files.write(outside,old);Files.createSymbolicLink(previous,outside);
  failed(()->CustomMapImporter.install(new ByteArrayInputStream(old),r,name,true),"backup symlink rejected");ok(Arrays.equals(Files.readAllBytes(outside),old),"symlink destination untouched");Files.delete(previous);
  Path custom=root.resolve("custom_maps");String[] legacy={"halo_royale.map","east_millworks.map","east_millworks_v4.map","east_millworks_v8_ab12cd34.map"};
  for(String f:legacy)Files.write(custom.resolve(f),new byte[]{7,8,9});Files.write(custom.resolve("east_millworks.bmp"),new byte[]{1});
  Files.createDirectories(root.resolve("maps"));Files.write(root.resolve("maps/bloodgulch.map"),old);Files.write(custom.resolve("east_millworks_custom.map"),old);
  int retired=LegacyRoyaleCleanup.runOnce(r);ok(retired==4,"retired exact known maps");
  for(String f:legacy){ok(!Files.exists(custom.resolve(f)),"absent from native/launcher scan "+f);ok(Arrays.equals(Files.readAllBytes(root.resolve("retired_custom_maps/"+f)),new byte[]{7,8,9}),"recoverable "+f);}
  ok(Files.exists(root.resolve("retired_custom_maps/east_millworks.bmp")),"preview retained");
  ok(Files.exists(installed)&&Files.exists(custom.resolve("east_millworks_custom.map"))&&Files.exists(root.resolve("maps/bloodgulch.map")),"other custom and stock retained");
  Files.write(custom.resolve("east_millworks.map"),old);ok(LegacyRoyaleCleanup.runOnce(r)==0&&Files.exists(custom.resolve("east_millworks.map")),"one-time operation preserves later explicit imports");
  ok(!LegacyRoyaleCleanup.legacyName("../halo_royale.map")&&!LegacyRoyaleCleanup.legacyName("bloodgulch_basement.map")&&!LegacyRoyaleCleanup.legacyName("east_millworks_v9.map"),"bounded filename allowlist");
  Path linked=root.resolve("linked");Files.createDirectory(linked);Files.createSymbolicLink(linked.resolve("custom_maps"),custom);
  failed(()->LegacyRoyaleCleanup.runOnce(linked.toFile()),"symlink map folder rejected");
  ok(Files.list(custom).noneMatch(p->p.toString().endsWith(".pending")),"no staged map leaks");
  System.out.println("MAP_UPDATE_CHECKS_OK "+checks);
 }
}'''
class CustomMapUpdateTests(unittest.TestCase):
 def test_real_java_import_and_retirement(self):
  with tempfile.TemporaryDirectory(prefix='halo-map-update-') as directory:
   p=Path(directory);src=p/'MapUpdatesTest.java';src.write_text(HARNESS)
   compiler=os.environ.get('JAVAC','javac');cmd=[compiler,'-source','17','-target','17','-d',str(p/'classes'),'-sourcepath',str(JAVA),str(src)]
   compile=subprocess.run(cmd,text=True,capture_output=True);self.assertEqual(compile.returncode,0,compile.stdout+compile.stderr)
   run=subprocess.run(['java','-cp',str(p/'classes'),'com.halo.decomp.MapUpdatesTest',str(p/'data')],text=True,capture_output=True)
   self.assertEqual(run.returncode,0,run.stdout+run.stderr);self.assertIn('MAP_UPDATE_CHECKS_OK',run.stdout);print(run.stdout.strip())
if __name__=='__main__':unittest.main()
