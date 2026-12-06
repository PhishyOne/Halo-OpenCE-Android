package com.halo.decomp;

import java.io.*;
import java.nio.file.Files;
import java.util.*;

/** Small catalog of local multiplayer files. Never downloads previews or
 * treats a campaign/resource cache as a multiplayer map. Native loading
 * remains the final compatibility check. */
final class WorkshopMapCatalog {
    static final int MAX_CUSTOM=128;
    static final class MapItem {
        final String id,name; final File file,preview;
        MapItem(String id,String name,File file,File preview){this.id=id;this.name=name;this.file=file;this.preview=preview;}
    }
    static List<MapItem> installed(File root){
        return installed(root, true);
    }
    static List<MapItem> installed(File root, boolean withPreviews){
        ArrayList<MapItem> out=new ArrayList<>();
        if(root==null)return out;
        File stock = new File(root, "maps");
        for (LauncherMatch.MapChoice map : LauncherMatch.STOCK) {
            File file = new File(stock, map.id + ".map");
            if (!file.isFile() || file.length() <= 2048 || Files.isSymbolicLink(file.toPath())) continue;
            out.add(new MapItem(map.id, map.label, file, withPreviews ? preview(stock, map.id) : null));
        }
        File folder=new File(root,"custom_maps");
        if(!folder.isDirectory()||Files.isSymbolicLink(folder.toPath()))return out;
        File[] candidates=folder.listFiles(f->CustomMapImporter.isValidName(f.getName()));
        if(candidates==null)return out;
        Arrays.sort(candidates,Comparator.comparing(File::getName,String.CASE_INSENSITIVE_ORDER));
        int added=0;
        for(File map:candidates){
            if(added>=MAX_CUSTOM)break;
            String name=map.getName(),id=name.substring(0,name.length()-4);
            try {
                String key=MatchWorkshop.checkedMap("ce:"+id);
                CustomMapImporter.validate(map,name);
                try(RandomAccessFile in=new RandomAccessFile(map,"r")){
                    in.seek(0x60); if(in.readUnsignedByte()!=1||in.readUnsignedByte()!=0)continue;
                }
                String label = "halo_royale".equals(id) ? "Halo Royale (East Millworks)" : id;
                if ("east_millworks".equals(id)) label = "East Millworks (Highlands)";
                out.add(new MapItem(key, label, map, withPreviews ? preview(folder, id) : null));
                added++;
            }catch(IOException|IllegalArgumentException ignored){}
        }
        return out;
    }
    private static File preview(File dir,String id){
        // Maps copied over LAN may carry an underscore and eight digest digits.
        String base=id.replaceFirst("_[0-9a-f]{8}$","");
        for(String name:base.equals(id)?new String[]{id}:new String[]{id,base}){
            File file=new File(dir,name+".bmp");
            try{CustomMapImporter.validateImport(file,file.getName());return file;}
            catch(IOException|RuntimeException unavailable){}
        }
        return null;
    }
    static String label(List<MapItem> maps,String id){
        for(MapItem m:maps)if(m.id.equals(id))return m.name;
        if(MatchWorkshop.campaignMap(id))return MatchWorkshop.CAMPAIGN_NAMES[Arrays.asList(MatchWorkshop.CAMPAIGN).indexOf(id.substring(9))];
        return (id.startsWith("ce:")?id.substring(3):id)+" (missing)";
    }
    static List<MapItem> campaign(File root){
        List<MapItem> result=new ArrayList<>();
        if(root==null)return result;
        File dir=new File(root,"maps");
        if(Files.isSymbolicLink(dir.toPath()))return result;
        for(int i=0;i<MatchWorkshop.CAMPAIGN.length;i++){
            String key="campaign:"+MatchWorkshop.CAMPAIGN[i];
            File file=new File(dir,MatchWorkshop.CAMPAIGN[i]+".map");
            if(!file.isFile()||file.length()<=2048||Files.isSymbolicLink(file.toPath()))continue;
            try(RandomAccessFile input=new RandomAccessFile(file,"r")){
                input.seek(96);if(input.readUnsignedByte()!=0||input.readUnsignedByte()!=0)continue;
                result.add(new MapItem(key,MatchWorkshop.CAMPAIGN_NAMES[i],file,preview(dir,MatchWorkshop.CAMPAIGN[i])));
            }catch(IOException|RuntimeException unavailable){}
        }
        return result;
    }
}
