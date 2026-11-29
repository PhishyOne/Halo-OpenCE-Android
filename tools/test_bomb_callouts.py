"""Compile real Android callout methods; verify queue/lifecycle and bundled WAVs."""
from pathlib import Path
import hashlib
import os
import subprocess
import tempfile
import unittest
import wave
from tools.harness import function
ROOT=Path(__file__).resolve().parents[1]
JAVA=ROOT/'port/android/app/src/main/java/com/halo/decomp/HaloActivity.java'
class BombCalloutsTest(unittest.TestCase):
    def test_actual_java_receiver_and_queue(self):
        src=JAVA.read_text()
        methods='\n'.join(function(src,name) for name in ('announceBomb','playCallout'))
        test=r'''
import java.util.*;
class CalloutTest {
    int bombAudioGeneration, rewardActiveStream;
    int[] bombSamples={10,11,12,13,14,15,16};
    boolean[] bombLoaded={true,true,true,true,true,true,true};
    boolean rewardAudioClosed, rewardActivityResumed=true,finishing,destroyed;
    SoundPool rewardCallouts=new SoundPool();
    Window window=new Window();
    static class Log {static void w(String tag,String message){}}
    static class SoundPool {
        List<Integer> played=new ArrayList<>(),stopped=new ArrayList<>();
        int play(int sample,float left,float right,int priority,int loop,float rate) {
            check(left==.9f&&right==.9f&&priority==1&&loop==0&&rate==1);played.add(sample);return played.size();
        }
        void stop(int stream) {stopped.add(stream);}
    }
    static class Window {View view=new View();View getDecorView(){return view;}}
    static class View {
        List<Runnable> tasks=new ArrayList<>();
        void postDelayed(Runnable task,long delay){check(delay==1900);tasks.add(task);}
        void drain(){List<Runnable> next=new ArrayList<>(tasks);tasks.clear();for(Runnable r:next)r.run();}
    }
    Window getWindow(){return window;}
    boolean isFinishing(){return finishing;}
    boolean isDestroyed(){return destroyed;}
    void runOnUiThread(Runnable r){r.run();}
    static int checks;
    static void check(boolean x){checks++;if(!x)throw new AssertionError("check "+checks);}
    METHODS
    public static void main(String[] args) {
        CalloutTest c=new CalloutTest();
        c.announceBomb(-1);c.announceBomb(7);check(c.rewardCallouts.played.isEmpty());
        c.announceBomb(3);check(c.rewardCallouts.played.equals(List.of(13)));
        c.announceBomb(0);check(c.rewardCallouts.played.equals(List.of(13,10))&&c.rewardCallouts.stopped.size()==1);
        c.announceBomb(6);check(c.rewardCallouts.played.equals(List.of(13,10,16))&&c.window.view.tasks.size()==1);
        c.window.view.drain();check(c.rewardCallouts.played.equals(List.of(13,10,16,12)));
        c.announceBomb(6);c.announceBomb(4);int n=c.rewardCallouts.played.size();
        c.window.view.drain();check(c.rewardCallouts.played.size()==n); // no stale CT win after a new round
        c.announceBomb(6);c.rewardActivityResumed=false;n=c.rewardCallouts.played.size();
        c.window.view.drain();check(c.rewardCallouts.played.size()==n);
        c.announceBomb(6);check(c.window.view.tasks.isEmpty());
        c.rewardActivityResumed=true;c.bombLoaded[0]=false;c.announceBomb(0);check(c.rewardCallouts.played.size()==n);
        c.destroyed=true;c.announceBomb(6);check(c.window.view.tasks.isEmpty());c.destroyed=false;
        c.rewardAudioClosed=true;c.announceBomb(6);check(c.window.view.tasks.isEmpty());c.rewardAudioClosed=false;
        c.finishing=true;c.announceBomb(6);check(c.window.view.tasks.isEmpty());c.finishing=false;
        c.rewardCallouts=null;c.announceBomb(6);check(c.window.view.tasks.isEmpty());
        System.out.println("PASS production Android bomb audio: "+checks+" checks");
    }
}
'''.replace('METHODS',methods)
        with tempfile.TemporaryDirectory() as folder:
            work=Path(folder);(work/'CalloutTest.java').write_text(test)
            built=subprocess.run(['javac','-d',str(work),str(work/'CalloutTest.java')],capture_output=True,text=True)
            self.assertEqual(built.returncode,0,built.stderr)
            run=subprocess.run(['java','-cp',str(work),'CalloutTest'],capture_output=True,text=True)
            self.assertEqual(run.returncode,0,run.stdout+run.stderr)
            print(run.stdout.strip())
    def test_final_round_does_not_overlap_stock_game_over(self):
        end=function((ROOT/'source/game/game_engine.c').read_text(),'game_engine_end_game')
        fixture="""
#include <assert.h>
#define game_engine_mode_active 0
#define game_engine_mode_postgame_delay 1
#define _multiplayer_sound_game_over 1
static struct {int postgame_state;float postgame_timer;} game_engine_globals;
static int bomb,voices,closed;
static int bomb_enabled(void){return bomb;}
static void game_engine_play_multiplayer_sound(int s){assert(s==1);voices++;}
static void ui_widgets_close_all(void){closed++;}
END
int main(void){
 game_engine_end_game();assert(voices==1&&closed==1&&game_engine_globals.postgame_timer==7);
 game_engine_end_game();assert(voices==1&&closed==1);
 game_engine_globals.postgame_state=game_engine_mode_active;bomb=1;
 game_engine_end_game();assert(closed==2);
#ifdef HALO_ANDROID
 assert(voices==1);
#else
 assert(voices==2);
#endif
 return 0;
}
""".replace('END',end)
        with tempfile.TemporaryDirectory() as folder:
            work=Path(folder);(work/'test.c').write_text(fixture)
            for android in (False,True):
                cmd=[os.environ.get('CC','cc'),'-std=gnu89','-Wall','-Werror','-Wno-unused-function']
                if android:cmd.append('-DHALO_ANDROID=1')
                built=subprocess.run(cmd+[str(work/'test.c'),'-o',str(work/'test')],capture_output=True,text=True)
                self.assertEqual(built.returncode,0,built.stderr)
                run=subprocess.run([str(work/'test')],capture_output=True,text=True)
                self.assertEqual(run.returncode,0,run.stderr)

    def test_wavs_and_native_bridge(self):
        samples={
            'halo_bomb_planted.wav':'38fc654133a334b8690265490f16b3035bf320c5ef3a75bf5761a896e61a6e34',
            'halo_bomb_attackers_win.wav':'fe9ecb6e0b26bf28d5da0afe305d78a0e451264f3c300e9fc263be85ab77342f',
            'halo_bomb_defenders_win.wav':'58461d222d8c20abda4721e10ab95cd272678dade19b5558506e55cbb2a5e209',
            'halo_bomb_go.wav':'3cddb1f5d8a61b14c25bbb135e01d023b25df245193d14a88bbd6c17a39f4447',
            'halo_bomb_moveout.wav':'a9f507150578920fa14b587774d7cf776d500873b2fdde8cb17309878f581795',
            'halo_bomb_locknload.wav':'5bf9e47d8049cbb01f07ef4103f1412b7657dd743d6f21213cf258a08024c480',
            'halo_bomb_defused.wav':'b86e5bcf3f715fbb245f39bbe5d2a279cee6e94a773e16a7e6860456e069ab25',
        }
        java=JAVA.read_text()
        for name,sha in samples.items():
            path=ROOT/'port/android/app/src/main/res/raw'/name
            with wave.open(str(path)) as w:
                self.assertEqual((w.getnchannels(),w.getsampwidth(),w.getframerate()),(1,1,22050))
                self.assertGreater(w.getnframes(),22050);self.assertLess(w.getnframes(),44100)
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(),sha)
            self.assertIn('R.raw.'+path.stem,java)
        bridge=(ROOT/'port/android/host/host_sdl.c').read_text()
        self.assertIn('host_android_callout("announceBomb",event)',function(bridge,'host_android_announce_bomb'))
        self.assertIn('host_android_announce_bomb',(ROOT/'port/android/host_imports.list').read_text())
        self.assertIn('host_android_announce_bomb(int event)',(ROOT/'port/android/guest/runtime/guest_host.h').read_text())
if __name__=='__main__':unittest.main()
