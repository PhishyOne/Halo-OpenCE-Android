package com.halo.decomp;
import java.io.*;
import java.nio.file.*;
import java.util.*;
import java.util.concurrent.atomic.AtomicInteger;
/** Optional loopback check with two real revisions of a self-contained CE map.
 * Use a separate directory for each revision. No game data is committed. */
public final class CustomMapUpgradeSmoke {
    static String hash(Path path)throws IOException {return LanMapTransfer.hex(LanMapTransfer.hash(path.toFile(),()->false));}
    public static void main(String[] args)throws Exception{
        if(args.length!=2) throw new IllegalArgumentException("Expected old and new .map paths");
        Path old=Path.of(args[0]),fresh=Path.of(args[1]);
        String name=fresh.getFileName().toString();
        if(!CustomMapImporter.isImportName(name)||!name.endsWith(".map"))
            throw new IllegalArgumentException("Use the original .map filename for the new file");
        CustomMapImporter.validateImport(old.toFile(),name);
        CustomMapImporter.validateImport(fresh.toFile(),name);
        if(hash(old).equals(hash(fresh)))throw new IllegalArgumentException("Supply two different revisions");
        String key="ce:"+name.substring(0,name.length()-4).toLowerCase(Locale.ROOT);
        Path host=Files.createTempDirectory("upgrade-host"),client=Files.createTempDirectory("upgrade-guest");
        try{
            Path target=Files.createDirectory(client.resolve("custom_maps")).resolve(name);
            Files.copy(fresh,Files.createDirectory(host.resolve("custom_maps")).resolve(name));
            for(boolean lobby:new boolean[]{false,true}){
                Files.copy(old,target,StandardCopyOption.REPLACE_EXISTING);
                AtomicInteger ask=new AtomicInteger();
                LanCustomMapTransfer.Confirm yes=(n,size,shared)->{
                    if(!name.equals(n)||size!=Files.size(fresh)||shared||ask.incrementAndGet()!=1)throw new AssertionError();
                    return true;
                };
                if(lobby){
                    LobbyModel.Plan plan=LobbyMapTransferTest.plan(key);
                    var sources=LobbyMapTransfer.catalog(host.toFile(),plan,s->{},()->false);
                    if(sources.size()!=1)throw new AssertionError();
                    try(var peer=new LobbyMapTransferTest.Peer(sources)){
                        LobbyMapTransfer.prepare(client.toFile(),plan,peer.connect(),s->{},()->false,yes);
                        peer.offsets.clear();
                        LobbyMapTransfer.prepare(client.toFile(),plan,peer.connect(),s->{},()->false,yes);
                        if(!peer.offsets.isEmpty())throw new AssertionError();
                    }
                }else{
                    var sources=LanCustomMapTransfer.catalog(host.toFile(),List.of(name),s->{},()->false);
                    try(var peer=new UnifiedMapToolsTest.Peer(sources)){
                        var offer=LanCustomMapTransfer.list(peer.connection()).get(0);
                        if(!LanCustomMapTransfer.receive(peer.connection(),client.toFile(),offer,s->{},()->false,yes))throw new AssertionError();
                        if(LanCustomMapTransfer.receive(peer.connection(),client.toFile(),offer,s->{},()->false,yes))throw new AssertionError();
                    }
                }
                NativeLobbyMatch.checkMap(client.toFile(),key);
                if(!hash(target).equals(hash(fresh))||!hash(target.resolveSibling(name+".previous")).equals(hash(old))||ask.get()!=1)throw new AssertionError();
                System.out.println((lobby?"Lobby":"Receive Maps")+" "+name+" PASS, one confirmation, verified backup, no repeat download, SHA256 "+hash(target));
            }
        }finally{LanMapTransferTest.erase(client);LanMapTransferTest.erase(host);}
    }
}
