"""Actual cue synthesis and multi-speaker mixer, compiled without audio hardware."""
import subprocess
from pathlib import Path
import unittest
import tempfile
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools.harness import function
ROOT=Path(__file__).resolve().parents[1]
def build_probe(folder):
 audio=(ROOT/'port/linux/src/voice_audio.c').read_text()
 start=audio.index('struct voice_slot\n{');slot=audio[start:audio.index('\n};',start)+3]
 prefix='''#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "voice_radio.h"
typedef int BOOL;
typedef uint64_t Uint64;
typedef void OpusDecoder;
#define TRUE 1
#define FALSE 0
#define VOICE_SLOTS 16
#define VOICE_FRAME_SAMPLES 960
#define VOICE_PREBUFFER_SAMPLES 2880
#define VOICE_RING_SAMPLES 24000
static int voice_lock;
static Uint64 SDL_GetTicks(void){return 1000;}
static void pthread_mutex_lock(int *p){(void)p;}
static void pthread_mutex_unlock(int *p){(void)p;}
'''
 text=prefix+slot+'''
static struct voice_slot voice_slots[VOICE_SLOTS];
static struct voice_radio voice_local_radio;
static float voice_volume=1.f;
'''+function(audio,'voice_audio_mix')+'''
static void check(int ok,const char *why){if(!ok){fprintf(stderr,"%s\\n",why);exit(1);}}
int main(int argc,char **argv){
 check(argc==2,"case required");
 if(!strcmp(argv[1],"cues")){
  struct voice_radio r={0};float energy=0;voice_radio_set(&r,1);
  for(int i=0;i<VOICE_RADIO_START_SAMPLES;i++){float f=voice_radio_sample(&r);check(isfinite(f)&&fabsf(f)<=.061f,"unbounded beep");energy+=f*f;}
  check(energy>1,"silent beep");voice_radio_set(&r,1);check(!r.start_remaining&&voice_radio_sample(&r)==0,"repeated beep");
  voice_radio_set(&r,0);energy=0;
  for(int i=0;i<VOICE_RADIO_END_SAMPLES;i++){float f=voice_radio_sample(&r);check(isfinite(f)&&fabsf(f)<.07f,"unbounded static");energy+=f*f;}
  check(energy>1&&voice_radio_sample(&r)==0,"missing or endless static");
 }else if(!strcmp(argv[1],"overlap")){
  float out[1920]={0};
  for(int j=0;j<8;j++){struct voice_slot *s=&voice_slots[j];s->used=s->playing=1;s->gain=s->left=s->right=1;s->count=960;s->heard_ms=1000;for(int k=0;k<960;k++)s->ring[k]=.02f;}
  voice_audio_mix(out,960);for(int k=0;k<1920;k++)check(fabsf(out[k]-.16f)<.000001f,"talker suppressed");
 }else if(!strcmp(argv[1],"tail-overlap")){
  float out[9600]={0};struct voice_slot *a=&voice_slots[0],*b=&voice_slots[1];a->used=1;a->gain=1;a->radio.transmitting=1;
  b->used=b->playing=1;b->gain=b->left=b->right=1;b->count=6000;b->heard_ms=1000;for(int k=0;k<6000;k++)b->ring[k]=.02f;
  voice_audio_mix(out,4800);check(!a->radio.transmitting&&!a->radio.end_remaining,"tail did not close");check(b->count==1200,"tail interrupted speech");
  for(int k=VOICE_RADIO_END_SAMPLES*2;k<9600;k++)check(fabsf(out[k]-.02f)<.000001f,"tail changed ongoing speech");
 }else if(!strcmp(argv[1],"short")){
  float out[1920]={0};struct voice_slot *s=&voice_slots[0];s->used=1;s->gain=s->left=s->right=1;s->count=960;s->heard_ms=700;for(int k=0;k<960;k++)s->ring[k]=.02f;
  voice_audio_mix(out,960);check(s->count==0,"short speech stuck in prebuffer");for(int k=0;k<1920;k++)check(fabsf(out[k]-.02f)<.000001f,"short speech cut off");
 }else check(0,"unknown case");return 0;
}
'''
 source=folder/'probe.c';source.write_text(text);binary=folder/'probe'
 subprocess.run(['cc','-std=c99','-Wall','-Wextra','-Werror','-I',str(ROOT/'port/linux/src'),str(source),'-lm','-o',str(binary)],check=True)
 return binary
class VoiceRadioTest(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.directory=tempfile.TemporaryDirectory(prefix='halo-radio-')
  cls.folder=Path(cls.directory.name);cls.probe=build_probe(cls.folder)
 @classmethod
 def tearDownClass(cls):cls.directory.cleanup()
 def test_cues_and_overlapping_voices(self):
  for case in ('cues','overlap','tail-overlap','short'):
   with self.subTest(case=case):subprocess.run([str(self.probe),case],check=True)
 def test_real_capture_policy(self):
  root=ROOT/'tools/harness';folder=self.folder/'capture';folder.mkdir()
  audio=ROOT/'port/linux/game/network_voice.c'
  sources={
   'update.inc':function(audio.read_text(),'network_voice_update'),
   'host_read.inc':function((ROOT/'port/android/host/host_touch.c').read_text(),'host_touch_read'),
   'touch_talk.inc':function((ROOT/'port/linux/src/touch_input.c').read_text(),'touch_input_push_to_talk'),
   'held.inc':function((ROOT/'port/linux/src/xinput_sdl.c').read_text(),'halo_push_to_talk_held')}
  for name,text in sources.items():(folder/name).write_text(text)
  binary=folder/'capture'
  subprocess.run(['cc','-std=gnu99','-O2','-Wall','-Werror','-Wno-unused-function','-Wno-unused-variable','-I',str(root/'include'),'-I',str(folder),str(root/'tests/voice_input.c'),'-lm','-o',str(binary)],check=True)
  for case in ('touch-release','open-to-manual','menus','keyboard-controller','host-policy','chat-console','session','tap-stretch','radio-cues'):
   with self.subTest(case=case):subprocess.run([str(binary),case],check=True)

if __name__=='__main__':unittest.main()
