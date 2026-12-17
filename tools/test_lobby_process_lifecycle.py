"""Run HaloActivity's actual destruction method with fake Android services."""
from pathlib import Path
import os
import subprocess
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
JAVA=ROOT/'port/android/app/src/main/java/com/halo/decomp'

class LobbyProcessLifecycleTest(unittest.TestCase):
    def test_actual_activity_cleanup_and_process_ownership(self):
        source=(JAVA/'HaloActivity.java').read_text()
        start=source.index('    protected void onDestroy() {')
        pos=source.index('{',start);depth=1;end=pos+1
        while depth:
            depth += (source[end]=='{')-(source[end]=='}');end+=1
        method=source[start:end]
        fixture='''
import java.io.File;
class BotRadio {
 static boolean listening;
 static void foreground(boolean on){listening=on;}
}
class FakeParent {
 protected void onDestroy(){android.os.Process.cleaned=true;}
}
class Dummy {
 static int calls;
 void cancel(){calls++;} void stop(){calls++;} void release(){calls++;}
 void stopDeviceInput(){calls++;} boolean isHeld(){return true;}
}
class Intent {
 boolean lobby;Intent(){}Intent(Object owner,Class<?> type){}
 boolean getBooleanExtra(String key,boolean fallback){return lobby;}
}
class HaloVideoCaptureService{}class NetworkSessionService{}
class RecordingLog{static void append(File root,String event,String detail){}}
class ActivityUnderTest extends FakeParent {
 static final String LOBBY_MATCH="lobby";
 boolean titleCaptureMode,titleReturning,lobbyBound,rewardActivityResumed,rewardAudioClosed;
 boolean rewardEnhancementsLoaded,rewardReconLoaded,rewardPhantomWarningLoaded;
 boolean finishing,changing;int rewardActiveStream;
 Object lobbyConnection;Intent intent=new Intent();
 Dummy titleCapture=new Dummy(),lanDiscoveryServer=new Dummy(),lanUpdateServer=new Dummy();
 Dummy lanBoardServer=new Dummy(),rewardCallouts=new Dummy(),touchControls=new Dummy(),multicastLock=new Dummy();
 int unbound,stopped;
 void publishVideoVisibility(boolean visible){}
 void unbindService(Object c){unbound++;}void stopService(Intent i){stopped++;}
 Intent getIntent(){return intent;}boolean isFinishing(){return finishing;}
 boolean isChangingConfigurations(){return changing;}File getExternalFilesDir(Object ignored){return null;}
 METHOD
}
public class LifecycleTest {
 static int checks;
 static void check(boolean ok,String why){checks++;if(!ok)throw new AssertionError(why);}
 public static void main(String[] args){
  for(int flags=0;flags<16;flags++){
   android.os.Process.killed=0;android.os.Process.cleaned=false;
   ActivityUnderTest a=new ActivityUnderTest();
   a.intent.lobby=(flags&1)!=0;a.finishing=(flags&2)!=0;
   a.changing=(flags&4)!=0;a.titleCaptureMode=(flags&8)!=0;a.lobbyBound=true;
   BotRadio.listening=!a.titleCaptureMode;
   a.onDestroy();
   if(BotRadio.listening)throw new AssertionError("Bot radio left active");
   boolean shouldExit=a.intent.lobby&&a.finishing&&!a.changing&&!a.titleCaptureMode;
   check(android.os.Process.killed==(shouldExit?42:0),"wrong process lifetime for flags "+flags);
   check(android.os.Process.cleaned,"SDL/Activity cleanup was skipped");
   if(!a.titleCaptureMode){check(a.unbound==1,"roster binding retained");check(a.stopped==2,"capture/network services retained");}
  }
  System.out.println("PASS actual HaloActivity lifecycle: "+checks+" checks");
 }
}
'''.replace('METHOD',method)
        with tempfile.TemporaryDirectory() as tmp:
            work=Path(tmp);(work/'android/os').mkdir(parents=True)
            (work/'android/os/Process.java').write_text('''package android.os;
public class Process {
 public static int killed;public static boolean cleaned;
 public static int myPid(){return 42;}
 public static void killProcess(int pid){if(!cleaned)throw new AssertionError("Killed before SDL cleanup");killed=pid;}
}''')
            (work/'LifecycleTest.java').write_text(fixture)
            built=subprocess.run(['javac','-d',str(work),str(work/'android/os/Process.java'),str(work/'LifecycleTest.java')],capture_output=True,text=True)
            self.assertEqual(built.returncode,0,built.stderr)
            result=subprocess.run(['java','-cp',str(work),'LifecycleTest'],check=True,capture_output=True,text=True)
            print(result.stdout.strip())

    def test_non_android_highlights_need_no_posix_header(self):
        with tempfile.TemporaryDirectory() as tmp:
            work=Path(tmp);(work/'unistd.h').write_text('#error unistd.h is not available on Windows\n')
            subprocess.run([os.environ.get('CC','cc'),'-std=gnu89','-Wall','-Wextra','-Werror',
                '-I',str(work),'-c',str(ROOT/'port/linux/game/highlight_moments.c'),'-o',str(work/'highlight.o')],check=True,capture_output=True,text=True)

if __name__=='__main__':unittest.main()
