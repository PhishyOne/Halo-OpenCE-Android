"""Real name grammar, Opus bank validation and temporary movement orders."""
import os
from pathlib import Path
import re
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


def probe(source, *args):
    with tempfile.TemporaryDirectory() as work:
        exe = Path(work)/"radio"
        subprocess.run([os.environ.get("CC","cc"),"-std=gnu11","-Werror","-I.", "-x","c","-",
                        "-ldl","-pthread","-o",str(exe)],cwd=ROOT,input=source,text=True,check=True)
        subprocess.run([str(exe),*args],cwd=ROOT,check=True,timeout=10)


class BotRadioTests(unittest.TestCase):
    def test_names(self):
        src=(ROOT/"port/linux/game/bots.c").read_text().split("void bots_network_player(")[1]
        names=re.findall(r'"([A-Za-z]+)"',src.split("};",1)[0])
        self.assertEqual(len(names),127)
        self.assertEqual(len(set(names)),127)
        self.assertTrue(all(len(n)<=11 for n in names))
        speech=(ROOT/"port/android/host/radio_words.h").read_text().split("radio_names[]")[1]
        vocab=re.findall(r'"([a-z |]+)"',speech.split("};",1)[0])
        self.assertEqual(len(vocab),127)
        aliases={"Bisenti":"be sent tea","Polaski":"pulaski","Rawley":"raleigh","Wellsley":"wellesley"}
        for name,allowed in zip(names,vocab):
            self.assertIn(aliases.get(name,name.lower()),allowed.split("|"))

    def test_calls_and_clips(self):
        probe(r'''
#define RADIO_PROBE
#include "port/android/host/host_radio.c"
#include <assert.h>
int main(void) {
    unsigned char all[127],copy[4096],bank[400000];
    int i,n;
    char phrase[120],grammar[8192];
    FILE *f=fopen("port/android/app/src/main/assets/bot_radio.opuspack","rb");
    assert(f);
    n=fread(bank,1,sizeof(bank),f);fclose(f);
    assert(!load_lines(bank,n-1));
    assert(load_lines(bank,n));
    atomic_store(&ready,1);atomic_store(&foreground,1);
    for(i=0;i<CLIPS;i++) assert(host_android_radio(3,i,copy,NULL)>0);
    assert(!host_android_radio(3,CLIPS,copy,NULL));
    assert(!host_android_radio(3,-1,copy,NULL));
    memset(all,1,sizeof(all));
    assert(radio_grammar(grammar,sizeof(grammar),all));
    assert(!radio_grammar(grammar,60,all));
    for(i=0;i<127;i++){
        char words[90],*p;
        strcpy(words,radio_names[i]);
        for(p=strtok(words,"|");p;p=strtok(NULL,"|")){
            assert(radio_parse(p,all)==(i+1)*8);
            snprintf(phrase,sizeof(phrase),"%s follow me",p);
            assert(radio_parse(phrase,all)==(i+1)*8+4);
            all[i]=0;assert(!radio_parse(phrase,all));all[i]=1;
        }
    }
    assert(!radio_parse("jenkins johnson",all));
    assert(!radio_parse("jenkins [unk]",all));
    assert(!radio_parse("i think johnson",all));
    assert(!radio_parse("follow me",all));
    assert(!radio_parse("jenkins do not follow me",all));
    assert(radio_parse("hey jenkins hold here",all)==21);
    assert(radio_parse("jenkins as you were",all)==22);
    assert(!radio_result("{\"conf\":0.6,\"text\":\"jenkins follow me\"}",all));
    assert(radio_result("{\"conf\":1,\"text\":\"jenkins\"}",all)==16);
    assert(host_android_radio(1,4,copy,all));
    assert(!host_android_radio(1,4,copy,all));
    host_android_radio(2,0,NULL,NULL);
    assert(!count && generation==1 && !outcome);
    return 0;
}
''')

    def test_temporary_orders(self):
        probe(r'''
#include <assert.h>
#include <stddef.h>
#define NONE -1
#define TRUE 1
#define FALSE 0
#define BOTS_MAXIMUM 127
#define TICKS_PER_SECOND 30
#define _bots_goal_none 0
#define _bots_goal_objective 1
typedef int boolean;
typedef struct {float x,y,z;} real_point3d;
struct bots_bot { long radio_order,radio_life,radio_until,radio_caller,goal_kind,player_index,unit_index;
    struct {int valid;} path; };
struct player_datum {long team_index,unit_index,quit_out_of_game;} players[3];
struct obj {struct {long parent_object_index; real_point3d position;} object;} objects[4];
struct bots_tick {struct player_datum *player; struct obj *object; long now; real_point3d position;};
struct data_iterator {int datum_index;};
struct {struct bots_bot bots[127];} bots_globals;
int carrier,vip,evade,bomb;
#define player_get(i) (&players[i])
#define object_get(i) (&objects[i])
#define game_time_get() 100
#define bomb_enabled() bomb
#define vip_bot_evading(i) evade
#define bots_carries_objective(p,i) carrier
#define vip_player_is_vip(i) vip
#define data_iterator_new(it,data) ((it)->datum_index=-1)
#define data_iterator_next(it) (++(it)->datum_index<3?&players[(it)->datum_index]:NULL)
#define bots_distance3d(a,b) ((a)->x-(b)->x)
#define bots_surface_below(a,b) 1
#define bots_set_goal(bot,k,point,surface) ((bot)->goal_kind=(k))
#include "port/linux/game/bot_radio_orders.h"
int main(void){
    struct bots_bot *bot=&bots_globals.bots[0];
    struct bots_tick tick={players,objects,100,{0}};
    bot->player_index=0;bot->unit_index=0;
    players[1].unit_index=1;players[2].unit_index=2;
    objects[0].object.parent_object_index=NONE;
    objects[1].object.position.x=9;
    assert(bots_radio_order(0,0,1,4));
    assert(radio_movement(bot,&tick)==2);
    assert(!bots_radio_order(0,0,2,5));
    objects[1].object.position.x=1;
    assert(radio_movement(bot,&tick)==1);
    assert(bots_radio_order(0,0,1,6));
    assert(!radio_movement(bot,&tick));
    assert(bots_radio_order(0,0,1,5));
    tick.now=340;
    assert(!radio_movement(bot,&tick));
    tick.now=105;carrier=1;
    assert(!bots_radio_order(0,0,1,4));
    assert(!bots_radio_order(0,0,1,5));
    vip=1;assert(bots_radio_order(0,0,1,5));
    evade=1;assert(!radio_movement(bot,&tick));
    assert(!bots_radio_order(0,0,1,5));
    evade=carrier=vip=0;
    assert(bots_radio_order(0,0,1,4));
    players[1].unit_index=3;
    assert(!radio_movement(bot,&tick));
    players[1].team_index=1;
    assert(!bots_radio_order(0,0,1,4));
    return 0;
}
''')

    def test_open_mic_speech_gate(self):
        # Exercise the same filter and frame size as Android. Speech comes
        # from the first spoken name in the shipped bank, no user recording.
        lib = ROOT / "port/third_party/rnnoise"
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp)/"mic"
            subprocess.run([os.environ.get("CC", "cc"), "-O2", "-std=gnu11",
                            "-I", str(lib/"include"), "port/android/host/host_speech.c",
                            *sorted((lib/"src").glob("*.c")), "-x", "c", "-",
                            "-lm", "-ldl", "-o", exe], cwd=ROOT, check=True, text=True, input=r'''
#include <assert.h>
#include <dlfcn.h>
#include <math.h>
#include <stdio.h>
#include <stdint.h>
extern int host_android_speech(float *);
static unsigned seed=4137;
static float noise(void) {
    seed=1664525*seed+1013904223;
    return (seed>>8)/8388608.f-1;
}
int main(void) {
    float x[960];
    for(int i=0;i<5;i++) {
        for(int n=0;n<500;n++) {
            for(int j=0;j<960;j++) {
                int k=n*960+j;
                switch(i) {
                case 0: x[j]=0; break;
                case 1: x[j]=.06f*noise(); break;
                case 2: x[j]=.03f*sinf(k*.0078539816f)+.01f*sinf(k*.015707963f)+.012f*noise(); break;
                case 3: x[j]=k%8000==0?.65f:0; break;
                default: x[j]=.06f*sinf(k*.057595865f); break;
                }
            }
            assert(!host_android_speech(x));
        }
        host_android_speech(NULL);
    }
    void *lib=dlopen("libopus.so.0",RTLD_NOW);
    if(!lib) return 77;
    void *(*create)(int,int,int *)=dlsym(lib,"opus_decoder_create");
    int (*decode)(void *,const unsigned char *,int,float *,int,int)=dlsym(lib,"opus_decode_float");
    void (*destroy)(void *)=dlsym(lib,"opus_decoder_destroy");
    assert(create && decode && destroy);
    void *decoder=create(48000,1,NULL);
    FILE *f=fopen("port/android/app/src/main/assets/bot_radio.opuspack","rb");
    assert(f && decoder && !fseek(f,4,SEEK_SET));
    int n,sent=0;
    while((n=fgetc(f))>0) {
        unsigned char packet[255];
        assert(fread(packet,1,n,f)==(size_t)n);
        assert(decode(decoder,packet,n,x,960,0)==960);
        sent+=host_android_speech(x);
    }
    assert(n==0 && sent>=5);
    for(int i=0;i<50;i++) {
        float silence[960]={0};
        int active=host_android_speech(silence);
        if(i>=35) assert(!active);
    }
    host_android_speech(NULL);
    destroy(decoder);
    fclose(f);
    dlclose(lib);
    return 0;
}
''')
            run = subprocess.run([exe], cwd=ROOT, timeout=15)
            if run.returncode == 77:
                self.skipTest("noise checks passed, install libopus.so.0 to check speech")
            run.check_returncode()
