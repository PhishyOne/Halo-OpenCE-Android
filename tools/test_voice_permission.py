"""Run HaloActivity's real permission methods with a fake Android permission result."""
from pathlib import Path
import subprocess
import tempfile
import unittest
from tools.test_playlist_return import method

ROOT=Path(__file__).resolve().parents[1]

class VoicePermissionTest(unittest.TestCase):
    def test_actual_overlay_inputs(self):
        source=(ROOT/'port/android/app/src/main/java/com/halo/decomp/TouchControls.java').read_text()
        names=['    private void publish()', '    public void reset()',
            '    private boolean held(', '    private void fingerDown(',
            '    private void fingerMoved(', '    private void fingerUp(',
            '    private boolean movedPastSlop(', '    private void startLook(']
        methods='\n'.join(method(source,name) for name in names)
        start=source.index('    private static final Kind[] KINDS')
        kinds=source[start:source.index('    };',start)+6]
        fixture='''package com.halo.decomp;
import java.util.*;
class Sparse<T> {
 final LinkedHashMap<Integer,T> values=new LinkedHashMap<>();
 T get(int id){return values.get(id);} void put(int id,T value){values.put(id,value);}
 void remove(int id){values.remove(id);}void clear(){values.clear();}
}
class Owners {
 final LinkedHashMap<Integer,Integer> values=new LinkedHashMap<>();
 int get(int id,int fallback){return values.getOrDefault(id,fallback);}
 void put(int id,int value){values.put(id,value);}void delete(int id){values.remove(id);}
 int size(){return values.size();}int valueAt(int i){return new ArrayList<>(values.values()).get(i);}
 int indexOfValue(int value){return new ArrayList<>(values.values()).indexOf(value);}void clear(){values.clear();}
}
class HaloActivity {boolean granted;int asks;boolean ensureVoicePermission(){asks++;return granted;}}
class Gyro {void reset(){}}
class Royale {boolean isExpanded(){return false;}boolean contains(float x,float y){return false;}}
public class OverlayVoiceProbe {
 static final int NOTHING=Integer.MIN_VALUE,LOOK=-5,ROYALE_MAP=-11,TOOLBAR_OPTIONS=-4,TOOLBAR_TOGGLE=-3;
 static final float SLOP=10;
 static class Kind {int bit,trigger;Kind(int b,int t,int g,String label,boolean face){bit=b;trigger=t;}}
 KINDS
 final TouchLayout layout=new TouchLayout();final TouchVoice voice=new TouchVoice();
 final Owners owners=new Owners();final Sparse<float[]> buttonTouches=new Sparse<>(),voiceTouches=new Sparse<>(),toolbarFingers=new Sparse<>();
 final int[] axes=new int[6];final Gyro gyroAim=new Gyro();final Royale royale=new Royale();
 final HaloActivity activity=new HaloActivity();
 int dragPointer=-1,dragControl=-1,lookPointer=-1,mapFinger=-1,openDialogs,hitTarget=TouchLayout.PUSH_TO_TALK;
 float lookX,lookY,scale=1,sensitivity=1;boolean stickFloating,hidden,editing,mapHoldHandled,royaleVisible;
 int sentBits,sentFire;
 Object getContext(){return activity;}float logical(float v){return v;}int hit(float x,float y){return hitTarget;}
 boolean inFloatingZone(float x,float y){return false;}boolean inGestureZone(float x,float y){return false;}
 void floatStick(float x,float y){}void moveStick(int control,float x,float y){}
 void cancelMapPress(){}void beginMapPress(int id,float x,float y){}void toolbarAction(int item){}
 void nativeLookReset(){}void nativeLook(float x,float y){}void invalidate(){}
 void nativeState(int lx,int ly,int rx,int ry,int lt,int rt,int bits){sentBits=bits;sentFire=rt;}
 METHODS
 static void check(boolean yes,String why){if(!yes)throw new AssertionError(why);}
 public static void main(String[] args){
  OverlayVoiceProbe p=new OverlayVoiceProbe();p.fingerDown(1,0,0);p.publish();
  check(p.sentBits==0&&p.owners.size()==0,"denied permission armed the real overlay");
  p.activity.granted=true;p.fingerDown(1,0,0);p.publish();
  check(p.sentBits==TouchVoice.TALK_BIT&&p.sentFire==0,"PTT not wired independently of firing");
  p.fingerUp(1,0,0);p.publish();check(p.sentBits==0,"PTT up did not release");
  p.hitTarget=TouchLayout.MIC_TOGGLE;p.fingerDown(2,0,0);p.publish();check(p.sentBits==0,"toggle armed on down");
  p.fingerUp(2,0,0);p.publish();check(p.sentBits==TouchVoice.TALK_BIT&&p.voice.latched(),"toggle did not latch");
  p.hitTarget=TouchLayout.PUSH_TO_TALK;p.fingerDown(3,0,0);
  p.hitTarget=TouchLayout.MIC_TOGGLE;p.fingerDown(4,0,0);p.fingerUp(4,0,0);p.publish();
  check(p.sentBits!=0&&!p.voice.latched(),"toggle off cancelled another PTT finger");
  p.fingerUp(3,0,0);p.publish();check(p.sentBits==0,"last PTT did not mute");
  p.fingerDown(5,0,0);p.fingerMoved(5,100,0);p.fingerUp(5,0,0);p.publish();
  check(p.sentBits==0,"drag out and back toggled voice");
  p.fingerDown(6,0,0);p.fingerUp(6,0,0);p.publish();check(p.sentBits!=0,"second valid toggle failed");
  p.reset();check(p.sentBits==0&&!p.voice.latched()&&p.owners.size()==0,"real lifecycle reset left voice active");
  p.fingerUp(6,0,0);p.publish();check(p.sentBits==0,"stale release rearmed voice");
  p.hitTarget=4;p.fingerDown(7,0,0);p.publish();check(p.sentFire==32767&&p.sentBits==0,"normal Fire changed");
  p.editing=true;p.publish();check(p.sentBits==0&&p.sentFire==0,"editor sent game or mic input");
 }
}
'''.replace('KINDS',kinds).replace('METHODS',methods)
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder);(p/'OverlayVoiceProbe.java').write_text(fixture)
            java=ROOT/'port/android/app/src/main/java/com/halo/decomp'
            build=subprocess.run(['javac','-d',folder,str(p/'OverlayVoiceProbe.java'),str(java/'TouchLayout.java'),str(java/'TouchVoice.java')],capture_output=True,text=True)
            self.assertEqual(build.returncode,0,build.stdout+build.stderr)
            result=subprocess.run(['java','-cp',folder,'com.halo.decomp.OverlayVoiceProbe'],capture_output=True,text=True)
            self.assertEqual(result.returncode,0,result.stdout+result.stderr)

    def test_permission_and_cancellation(self):
        source=(ROOT/'port/android/app/src/main/java/com/halo/decomp/HaloActivity.java').read_text()
        methods=method(source,'    boolean ensureVoicePermission()')+'\n'+method(source,'    public void onRequestPermissionsResult(')
        fixture='''
class android {
 static class Manifest {static class permission {static final String RECORD_AUDIO="record";}}
 static class content {static class pm {static class PackageManager {static final int PERMISSION_GRANTED=0;}}}
}
class HaloNotice {
 static final int LENGTH_LONG=1;static String message;
 static HaloNotice makeText(Object context,String text,int duration){message=text;return new HaloNotice();}
 void show(){}
}
class Controls {int resets;void reset(){resets++;}}
class Parent {int delegated;public void onRequestPermissionsResult(int code,String[] p,int[] g){delegated++;}}
public class VoicePermissionProbe extends Parent {
 static final int VOICE_PERMISSION=403;boolean voicePermissionPending;
 Controls touchControls=new Controls();int grant=-1,requests;
 int checkSelfPermission(String permission){return grant;}
 void requestPermissions(String[] permissions,int code){
  check(code==VOICE_PERMISSION&&permissions.length==1&&permissions[0].equals("record"),"wrong permission request");requests++;
 }
 METHODS
 static void check(boolean yes,String why){if(!yes)throw new AssertionError(why);}
 public static void main(String[] args){
  VoicePermissionProbe p=new VoicePermissionProbe();
  check(!p.ensureVoicePermission()&&p.requests==1,"missing permission must not arm a microphone");
  check(!p.ensureVoicePermission()&&p.requests==1,"pending permission requested twice");
  p.onRequestPermissionsResult(403,new String[]{"record"},new int[]{-1});
  check(!p.voicePermissionPending&&p.touchControls.resets==1&&HaloNotice.message.contains("not granted"),"denial must cancel talk");
  check(!p.ensureVoicePermission()&&p.requests==2,"only a fresh gesture retries permission");
  p.grant=0;p.onRequestPermissionsResult(403,new String[]{"record"},new int[]{0});
  check(p.touchControls.resets==2&&HaloNotice.message.contains("Hold PTT"),"grant must require a fresh talk gesture");
  check(p.ensureVoicePermission()&&p.requests==2,"granted permission should not prompt");
  p.onRequestPermissionsResult(403,new String[0],new int[0]);
  check(p.touchControls.resets==3&&HaloNotice.message.contains("not granted"),"dismissed request must be safe");
  p.onRequestPermissionsResult(900,new String[0],new int[0]);
  check(p.delegated==1,"other SDL permissions must be delegated");
 }
}
'''.replace('METHODS',methods)
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder);(p/'VoicePermissionProbe.java').write_text(fixture)
            subprocess.run(['javac','-d',folder,str(p/'VoicePermissionProbe.java')],check=True,capture_output=True,text=True)
            result=subprocess.run(['java','-cp',folder,'VoicePermissionProbe'],capture_output=True,text=True)
            self.assertEqual(result.returncode,0,result.stdout+result.stderr)

if __name__=='__main__':unittest.main()
