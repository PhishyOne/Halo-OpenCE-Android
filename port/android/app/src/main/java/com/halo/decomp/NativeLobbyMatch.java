package com.halo.decomp;

import java.io.File;
import java.io.IOException;
import java.io.RandomAccessFile;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.HashSet;
import java.util.Locale;
import java.util.List;
import java.util.Set;

/** One immutable, local-process launch. The native player name has 11 UTF-16
 * units; the full lobby name and career identity are never rewritten. */
final class NativeLobbyMatch {
    private static final String HEX="0123456789abcdef";
    private NativeLobbyMatch() {}

    static void checkMap(File root,String map) throws IOException {
        MatchWorkshop.checkedMap(map);
        boolean custom=map.startsWith("ce:");
        String id=custom?map.substring(3):MatchWorkshop.campaignMap(map)?map.substring(9):map;
        File dir=new File(root,custom?"custom_maps":"maps");
        File file=new File(dir,id+".map");
        if(root==null||Files.isSymbolicLink(dir.toPath()))
            throw new IOException("Unsafe map folder");
        if(custom&&!file.exists()){
            String[] names=dir.list();
            if(names!=null)for(String name:names)if(name.equalsIgnoreCase(id+".map")){
                if(file.exists())throw new IOException("Ambiguous custom map filename");
                file=new File(dir,name);
            }
        }
        validateMapFile(file,map);
    }

    static void validateMapFile(File file,String map) throws IOException {
        MatchWorkshop.checkedMap(map);
        boolean custom=map.startsWith("ce:");
        boolean campaign=MatchWorkshop.campaignMap(map);
        String id=custom?map.substring(3):campaign?map.substring(9):map;
        if(Files.isSymbolicLink(file.toPath())||
                !file.isFile()||file.length()<=2048)
            throw new IOException("Missing "+id+". Use Tools to receive or repair the map.");
        if(custom)CustomMapImporter.validate(file,id+".map");
        byte[] header=new byte[2048];
        try(RandomAccessFile input=new RandomAccessFile(file,"r")){input.readFully(header);}
        int end=32;
        while(end<64&&header[end]!=0)end++;
        String scenario=new String(header,32,end-32,StandardCharsets.US_ASCII);
        java.nio.ByteBuffer bytes=java.nio.ByteBuffer.wrap(header).order(java.nio.ByteOrder.LITTLE_ENDIAN);
        if(bytes.getInt(0)!=0x68656164||bytes.getInt(2044)!=0x666f6f74||
                bytes.getInt(4)!=(custom?609:5)||bytes.getShort(96)!=(campaign?0:1)||!scenario.equalsIgnoreCase(id))
            throw new IOException(id+" has an incompatible "+(campaign?"campaign":"multiplayer")+" map header.");
    }

    private static String shorten(String value,int units) {
        int end=Math.min(value.length(),units);
        if(end>0&&Character.isHighSurrogate(value.charAt(end-1)))end--;
        return value.substring(0,end);
    }
    private static String uniqueName(String name,Set<String> used) {
        String candidate=shorten(name,11);
        for(int n=2;!used.add(candidate.toLowerCase(Locale.ROOT));n++){
            String suffix="~"+n;
            candidate=shorten(name,11-suffix.length())+suffix;
        }
        return candidate;
    }
    private static String encodeSeat(LobbyModel.Member member,Set<String> names){
        StringBuilder roster=new StringBuilder();
        int armor=member.color;
        roster.append(member.team==LobbyModel.NO_TEAM?'2':(char)('0'+member.team))
            .append(HEX.charAt(armor>>>4)).append(HEX.charAt(armor&15));
        String name=uniqueName(member.name,names);
        for(int j=0;j<name.length();j++){
            char c=name.charAt(j);
            for(int shift=12;shift>=0;shift-=4)roster.append(HEX.charAt((c>>>shift)&15));
        }
        return roster.toString();
    }

    static void publishLateSeat(File directory,LobbyModel.Snapshot snapshot,String peer,String local){
        String round=snapshot.round.replace("-","").substring(0,13);
        File active=new File(directory,"lobby-active.txt");
        try{
            String expected=round+" "+local;
            if(active.length()!=expected.length() ||
                    !expected.equals(new String(Files.readAllBytes(active.toPath()),StandardCharsets.US_ASCII)))
                throw new IllegalArgumentException("Host is loading or finishing the match. Try again shortly.");
            byte[] ip=LanUpdateProtocol.privateAddress(peer);
            if(ip==null)throw new IllegalArgumentException("Invalid player address.");
            Set<String> names=new HashSet<>();
            String row="";
            for(LobbyModel.Member m:snapshot.members)row=encodeSeat(m,names);
            StringBuilder record=new StringBuilder(round).append(' ');
            for(byte octet:ip)record.append(HEX.charAt((octet&255)>>>4)).append(HEX.charAt(octet&15));
            record.append(' ').append(row);
            File target=new File(directory,"lobby-seat-"+(snapshot.members.size()-1)+".txt");
            File temp=new File(directory,target.getName()+".tmp");
            Files.write(temp.toPath(),record.toString().getBytes(StandardCharsets.US_ASCII));
            Files.move(temp.toPath(),target.toPath(),java.nio.file.StandardCopyOption.ATOMIC_MOVE,
                java.nio.file.StandardCopyOption.REPLACE_EXISTING);
        }catch(IOException e){throw new IllegalArgumentException("Host is loading or finishing the match. Try again shortly.",e);}
    }
    static final class Result {
        final boolean completed;
        final String message;
        Result(boolean completed,String message){this.completed=completed;this.message=message;}
    }
    static Result result(File directory,String round){
        File receipt=new File(directory,"lobby-return.txt");
        if(receipt.length()>0&&receipt.length()<512){
            try(java.io.BufferedReader reader=Files.newBufferedReader(receipt.toPath(),StandardCharsets.UTF_8)){
                String tag=reader.readLine(),outcome=reader.readLine(),message=reader.readLine();
                if(tag!=null&&tag.length()==13&&round.replace("-","").startsWith(tag)&&
                        ("complete".equals(outcome)||"stopped".equals(outcome))&&
                        message!=null&&!message.isEmpty()&&message.length()<=150&&reader.readLine()==null)
                    return new Result("complete".equals(outcome),message);
            }catch(IOException ignored){}
        }
        return new Result(false,"Halo closed without confirming the match result.");
    }

    static String[] arguments(LobbyModel.Snapshot snapshot,String local,String peer,List<String> guestAddresses){
        LobbyModel.StartReview review=LobbyModel.StartReview.selected(snapshot);
        if(!review.blocker.isEmpty())throw new IllegalArgumentException(review.blocker);
        boolean hosting=snapshot.me().host;
        if(LanUpdateProtocol.privateAddress(local)==null||(!hosting&&LanUpdateProtocol.privateAddress(peer)==null))
            throw new IllegalArgumentException("The lobby host needs a private LAN address.");
        MatchWorkshop.Entry e=review.entry;
        Set<String> names=new HashSet<>();
        StringBuilder roster=new StringBuilder();
        int seat=-1;
        for(int i=0;i<review.members.size();i++){
            LobbyModel.Member member=review.members.get(i);
            if(member.host!=(i==0))throw new IllegalArgumentException("Invalid host seat");
            if(member.id.equals(snapshot.self))seat=i;
            if(i!=0)roster.append(',');
            roster.append(encodeSeat(member,names));
        }
        if(seat<0||(hosting!=(seat==0)))throw new IllegalArgumentException("Missing local seat");
        StringBuilder bindings=new StringBuilder();
        if(hosting){
            if(guestAddresses.size()!=review.members.size()-1)throw new IllegalArgumentException("Player connections changed.");
            bindings.append("00000000");
            Set<String> addresses=new HashSet<>();
            for(String address:guestAddresses){
                byte[] ip=LanUpdateProtocol.privateAddress(address);
                if(ip==null||!addresses.add(address))throw new IllegalArgumentException("Review duplicate or missing player connections.");
                for(byte octet:ip)bindings.append(HEX.charAt((octet&255)>>>4)).append(HEX.charAt(octet&15));
            }
        }
        Boolean radio=NativeMatchRules.radio(e.preset);
        return new String[]{snapshot.plan.playlist?"--launcher-playlist":"--launcher-lan",e.map,e.preset.base,NativeMatchRules.encode(e.preset),
            snapshot.round.replace("-","").substring(0,13),Integer.toString(seat),roster.toString(),
            Integer.toString(review.allocation.bots()),Integer.toString(review.allocation.red),
            (e.coop()?MatchWorkshop.CAMPAIGN_DIFFICULTIES:MatchWorkshop.DIFFICULTIES)[e.bots.difficulty].toLowerCase(Locale.ROOT),
            hosting?"":peer,Boolean.toString(e.killstreak),Boolean.toString(radio==null||radio),local,bindings.toString()};
    }
}
