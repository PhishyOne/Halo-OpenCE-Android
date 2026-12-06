"""Exercise the launcher's real return gate, including a missing Activity result."""
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
JAVA = ROOT / 'port/android/app/src/main/java/com/halo/decomp'

def method(source, signature):
    start = source.index(signature)
    end = source.index('{', start) + 1
    depth = 1
    while depth:
        depth += (source[end] == '{') - (source[end] == '}')
        end += 1
    return source[start:end]

class PlaylistReturnTest(unittest.TestCase):
    def test_actual_launcher_return_gate(self):
        actual = method((JAVA / 'LauncherActivity.java').read_text(),
                        '    private void resumeLobbyAfterGame()')
        fixture = '''
class HaloVideoCaptureService {}
class Intent { Intent(Object a, Class<?> c) {} }
class RecordingLog { static void append(Object root,String event,String info) {} }
class Lobby { int returns; void returned() { returns++; } }
class View { int scheduled; void postDelayed(Runnable r,int delay) { scheduled++; } }
class Window { View view=new View(); View getDecorView() { return view; } }
public class ReturnGate {
 boolean launcherResumed=true,lobbyGameStarted=true,lobbyActivityReturned;
 boolean lobbyGameLeftLauncher;
 Object dataRoot; Lobby lobbyUi=new Lobby(); int process,stopped;
 Window window=new Window();
 int gameProcessStatus() { return process; }
 void stopService(Intent i) { stopped++; }
 Window getWindow() { return window; }
 METHOD
 static void check(boolean yes,String why) { if(!yes)throw new AssertionError(why); }
 public static void main(String[] args) {
  ReturnGate a=new ReturnGate();
  a.resumeLobbyAfterGame();
  check(a.lobbyUi.returns==0,"not yet handed to the game");
  a.lobbyGameLeftLauncher=true; a.process=1; a.resumeLobbyAfterGame();
  check(a.lobbyUi.returns==0,"live game keeps ownership");
  a.process=-1; a.resumeLobbyAfterGame();
  check(a.lobbyUi.returns==0,"unknown process state fails closed");
  a.process=0; a.resumeLobbyAfterGame();
  check(a.lobbyUi.returns==1,"foreground return after game exit must work without Activity result");
  check(a.stopped==1&&!a.lobbyGameStarted,"cleanup and consume launch exactly once");
  a.resumeLobbyAfterGame();check(a.lobbyUi.returns==1,"duplicate return");
  ReturnGate callback=new ReturnGate();callback.lobbyActivityReturned=true;
  callback.resumeLobbyAfterGame();check(callback.lobbyUi.returns==1,"normal Activity result");
  ReturnGate hidden=new ReturnGate();hidden.lobbyGameLeftLauncher=true;hidden.launcherResumed=false;
  hidden.resumeLobbyAfterGame();check(hidden.lobbyUi.returns==0,"background launcher cannot start next game");
  System.out.println("PASS actual launcher return gate");
 }
}
'''.replace('METHOD', actual)
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder); (path/'ReturnGate.java').write_text(fixture)
            compile=subprocess.run(['javac','-d',folder,str(path/'ReturnGate.java')],
                                   text=True,capture_output=True)
            self.assertEqual(compile.returncode,0,compile.stderr)
            run=subprocess.run(['java','-cp',folder,'ReturnGate'],text=True,capture_output=True)
            self.assertEqual(run.returncode,0,run.stdout+run.stderr)

if __name__ == '__main__': unittest.main()
