"""Actual launcher destruction and session transfer across Activity recreation."""
from pathlib import Path
import subprocess
import tempfile
import unittest
from tools.test_playlist_return import method

ROOT=Path(__file__).resolve().parents[1]
JAVA=ROOT/'port/android/app/src/main/java/com/halo/decomp'

class LobbySessionRetentionTest(unittest.TestCase):
    def test_actual_activity_detachment(self):
        detach=method((JAVA/'LauncherLobbyUi.java').read_text(),'    boolean detachForGame()')
        destroy=method((JAVA/'LauncherActivity.java').read_text(),'    protected void onDestroy()')
        fixture='''package com.halo.decomp;
import java.util.*;
class Resource { boolean closed; void close(){closed=true;} void pauseTitle(){} void destroy(){} }
class LanLobbyTransport { static class Host extends Resource{} static class Client extends Resource{} }
class LanMapServer extends Resource{} class LanUpdateServer extends Resource{}
class LobbyModel { static class Snapshot{} } class WorkshopMapCatalog { static class MapItem{} }
class Handler { void removeCallbacks(Runnable r){} }
class Executor { boolean stopped;void shutdownNow(){stopped=true;} }
class Ui {
 boolean closed,inGame=true;int generation,closes;
 LanLobbyTransport.Host host=new LanLobbyTransport.Host();LanLobbyTransport.Client guest;
 LobbyModel.Snapshot snapshot=new LobbyModel.Snapshot();String launchedRound="round";
 LanMapServer mapServer=new LanMapServer();LanUpdateServer updateServer=new LanUpdateServer();
 List<WorkshopMapCatalog.MapItem> sessionMaps=List.of();Handler ui=new Handler();Runnable tick=()->{};
 Executor work=new Executor(),maps=new Executor();
 void keepAwake(boolean value){}
 void close(){closes++;closed=true;if(host!=null)host.close();}
 DETACH
}
class Parent {boolean destroyed;protected void onDestroy(){destroyed=true;} }
class Owner extends Parent {
 Ui lobbyUi=new Ui();boolean lobbyGameStarted=true,finishing;
 Resource titleBackdrop,remoteReelPlayer,socialUi,livePeerMonitor,lanMapRepair;
 boolean isFinishing(){return finishing;}void stopBoardSharing(){}
 DESTROY
}
public class RetentionTest {
 static void check(boolean yes,String why){if(!yes)throw new AssertionError(why);}
 public static void main(String[] args){
  Owner a=new Owner();Ui old=a.lobbyUi;LanLobbyTransport.Host transport=old.host;
  a.onDestroy();LobbySessionService.Session saved=LobbySessionService.take();
  check(saved!=null,"running session lost when launcher Activity was destroyed");
  check(saved.host==transport&&!transport.closed,"live TCP host was closed");
  check(saved.round.equals("round")&&saved.snapshot!=null,"round ownership lost");
  check(old.closed&&old.work.stopped&&old.maps.stopped&&a.destroyed,"old UI work was not retired");
  check(old.host==null&&old.snapshot==null&&old.closes==0,"old UI still owns retained transports");
  check(LobbySessionService.take()==null,"session adopted twice");
  Owner finished=new Owner();Ui finishUi=finished.lobbyUi;finished.finishing=true;finished.onDestroy();
  check(finishUi.closes==1&&LobbySessionService.take()==null,"intentional close retained lobby");
  Owner idle=new Owner();Ui idleUi=idle.lobbyUi;idleUi.inGame=false;idle.onDestroy();
  check(idleUi.closes==1&&LobbySessionService.take()==null,"idle lobby survived close");
  System.out.println("PASS actual launcher Activity recreation and session ownership");
 }
}
'''.replace('DETACH',detach)
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            sources={
                'android/app/Service.java':'package android.app; public class Service {public android.os.IBinder onBind(android.content.Intent i){return null;}}',
                'android/content/Intent.java':'package android.content; public class Intent {}',
                'android/os/IBinder.java':'package android.os; public interface IBinder {}',
                'android/os/Binder.java':'package android.os; public class Binder implements IBinder {}',
                'com/halo/decomp/LobbySessionService.java':(JAVA/'LobbySessionService.java').read_text()}
            for name,text in sources.items():
                path=root/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_text(text)
            test=root/'com/halo/decomp/RetentionTest.java'
            for negative in (False,True):
                code=destroy
                if negative:
                    code=code.replace('if(!lobbyGameStarted||isFinishing()||!lobbyUi.detachForGame())lobbyUi.close();','lobbyUi.close();')
                    self.assertNotEqual(code,destroy)
                test.write_text(fixture.replace('DESTROY',code))
                built=subprocess.run(['javac','-d',folder,*map(str,root.rglob('*.java'))],text=True,capture_output=True)
                self.assertEqual(built.returncode,0,built.stderr)
                run=subprocess.run(['java','-cp',folder,'com.halo.decomp.RetentionTest'],text=True,capture_output=True)
                if negative:self.assertNotEqual(run.returncode,0,'old unconditional close escaped regression')
                else:self.assertEqual(run.returncode,0,run.stdout+run.stderr)

if __name__=='__main__': unittest.main()
