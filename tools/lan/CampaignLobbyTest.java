package com.halo.decomp;

import java.io.*;
import java.nio.*;
import java.nio.file.*;
import java.util.*;

/** Real lobby model, wire codec, native arguments, and campaign header checks. */
public final class CampaignLobbyTest {
    static int checks;
    static void check(boolean yes,String why){checks++;if(!yes)throw new AssertionError(why);}
    static void invalid(Runnable run){
        try{run.run();throw new AssertionError("Invalid campaign setup accepted");}
        catch(IllegalArgumentException expected){checks++;}
    }
    public static void main(String[] args)throws Exception {
        MatchWorkshop.Preset coop=MatchWorkshop.Preset.standard("coop");
        MatchWorkshop.Entry e=new MatchWorkshop.Entry("campaign:a10",coop,MatchWorkshop.Bots.ffa(8,1),true);
        check(e.coop()&&!coop.teams()&&!e.killstreak&&e.bots.count==0,"campaign has original rules and no multiplayer bots");
        invalid(()->new MatchWorkshop.Entry("bloodgulch",coop,e.bots,false));
        invalid(()->new MatchWorkshop.Entry("campaign:a10",MatchWorkshop.Preset.standard("slayer"),e.bots,false));
        invalid(()->new MatchWorkshop.Entry("campaign:../a10",coop,e.bots,false));
        invalid(()->new MatchWorkshop.Entry("campaign:a10",coop,MatchWorkshop.Bots.ffa(0,5),false));
        invalid(()->new MatchWorkshop.Playlist(LobbyModel.token(),"Campaign",List.of(e),false,false));
        MatchWorkshop.Library lib=MatchWorkshop.Library.empty().withQuick(e);
        check(!lib.playlistEntry("sidewinder").coop()&&lib.playlistEntry("sidewinder").map.equals("sidewinder"),"adding a playlist match after campaign selection stays competitive");
        LobbyModel model=new LobbyModel("Host",0,LobbyModel.Plan.from(lib));
        check(model.reviewStart(0,new Random()).blocker.isEmpty(),"host may begin and accept friends later");
        LobbyModel.Snapshot start=model.beginStart(model.reviewStart(0,new Random()),false,0);
        check(start.released&&start.members.size()==1,"solo host technical launch");
        String[] nativeArgs=NativeLobbyMatch.arguments(start,"192.168.43.1","",List.of());
        check(nativeArgs[1].equals("campaign:a10")&&nativeArgs[2].equals("coop")&&nativeArgs[9].equals("normal"),"mission and actual co-op difficulty");
        check(nativeArgs[7].equals("0")&&nativeArgs[8].equals("0")&&nativeArgs[11].equals("false"),"no synthetic bots or killstreaks");
        Path root=Files.createTempDirectory("halo-campaign-lobby-");
        try{
            MatchWorkshop.write(root.toFile(),lib);
            check(MatchWorkshop.read(root.toFile()).quick.coop(),"saved campaign selection survives reload");
            Path maps=Files.createDirectory(root.resolve("maps"));
            for(String id:MatchWorkshop.CAMPAIGN){
                byte[] bytes=new byte[2050];ByteBuffer h=ByteBuffer.wrap(bytes).order(ByteOrder.LITTLE_ENDIAN);
                h.putInt(0,0x68656164).putInt(4,5).putShort(96,(short)0).putInt(2044,0x666f6f74);
                System.arraycopy(id.getBytes("US-ASCII"),0,bytes,32,id.length());
                Files.write(maps.resolve(id+".map"),bytes);
                NativeLobbyMatch.checkMap(root.toFile(),"campaign:"+id);checks++;
            }
            check(WorkshopMapCatalog.campaign(root.toFile()).size()==10,"all ten campaign missions");
            Files.writeString(root.resolve("lobby-active.txt"),start.round.replace("-","").substring(0,13)+" 192.168.43.1");
            model.lateSeats=(snapshot,peer,local)->NativeLobbyMatch.publishLateSeat(root.toFile(),snapshot,peer,local);
            LobbyModel.Joined joined=model.join("Guest",2,1,"192.168.43.1","192.168.43.2");
            String[] guest=NativeLobbyMatch.arguments(joined.snapshot,"192.168.43.2","192.168.43.1",List.of());
            check(guest[5].equals("1")&&guest[10].equals("192.168.43.1"),"campaign guest joins active host");
            check(Files.readString(root.resolve("lobby-seat-1.txt")).endsWith("20200470075006500730074"),"host publishes guest campaign seat");
            ByteArrayOutputStream encoded=new ByteArrayOutputStream();
            LobbyWire.writeResponse(encoded,new LobbyWire.Response(joined.secret,joined.snapshot,""));
            check(LobbyWire.readResponse(new ByteArrayInputStream(encoded.toByteArray())).snapshot.entry().coop(),"campaign crosses real lobby codec");
        } finally {
            try(var paths=Files.walk(root)){for(Path p:paths.sorted(Comparator.reverseOrder()).toList())Files.delete(p);}
        }
        System.out.println("CampaignLobbyTest PASS ("+checks+" checks)");
    }
}
