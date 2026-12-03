"""Play-night regressions: real camouflage policy and in-game Bomb HUD."""
from pathlib import Path
import os
import subprocess
from tools.harness import function

ROOT=Path(__file__).resolve().parents[1]
GAME=ROOT/'port/linux/game'

def compile_run(tmp_path,code,extra=()):
    source=tmp_path/'check.c';source.write_text(code)
    binary=tmp_path/'check'
    subprocess.run([os.environ.get('CC','cc'),'-std=gnu89','-Wall','-Werror',
                    '-I'+str(GAME),str(source),*map(str,extra),'-o',str(binary)],check=True)
    subprocess.run([str(binary)],check=True)

def test_camouflage_stays_imprecise_at_distance(tmp_path):
    compile_run(tmp_path,r'''
#include <assert.h>
#include "bots_combat.h"
int main(void){
    int i,misses=0;
    float error=bots_combat_camo_error(12.0f,1.0f);
    assert(error==6.0f);
    assert(bots_combat_camo_error(1.0f,1.0f)==0.0f);
    assert(bots_combat_camo_error(12.0f,0.0f)==0.0f);
    assert(bots_combat_camo_error(12.0f,.5f)==error*.5f);
    assert(bots_combat_camo_error(1000.0f,1.0f)==8.0f);
    for(i=0;i<10000;i++){
        float aim=(bots_combat_hash01(15^0xCA403UL,i)*2.0f-1.0f)*error;
        if(aim>1.7f||aim< -1.7f)misses++;
    }
    assert(misses>6000&&misses<8500);
    return 0;
}
''',[GAME/'bots_combat.c'])

def test_bomb_prompt_and_bar_render_without_scoreboard(tmp_path):
    draw=function((ROOT/'source/interface/hud.c').read_text(),'hud_draw_bomb_objective')
    compile_run(tmp_path,r'''
#include <assert.h>
#include <wchar.h>
#define NONE (-1)
#define PIN(v,a,b) ((v)<(a)?(a):(v)>(b)?(b):(v))
typedef struct {short x0,y0,x1,y1;} rectangle2d;
typedef struct {float alpha,red,green,blue;} real_argb_color;
static struct {struct {rectangle2d window_bounds,viewport_bounds;} camera;} render={{{0,0,854,480},{0,0,854,480}}};
static int enabled=1,playing=1,progress=-1,texts,bars;
static long hud_get_font_index(void){return 1;}
static int bomb_enabled(void){return enabled;}
static int game_engine_in_play(void){return playing;}
static void bomb_format_title(long i,wchar_t *s){assert(i==9);s[0]='X';s[1]=0;}
static int bomb_hud_progress(long i){assert(i==9);return progress;}
static void draw_string_set_draw_mode(long f,long a,int b,int c,real_argb_color *d){(void)f;(void)a;(void)b;(void)c;(void)d;}
static void rasterizer_draw_unicode_string(rectangle2d *b,void *a,void *c,int d,wchar_t *s){(void)a;(void)c;(void)d;assert(s[0]=='X'&&b->y0>0&&b->y1<240);texts++;}
static void draw_quad(rectangle2d *b,unsigned int color){assert(b->x1>b->x0);(void)color;bars++;}
'''+draw+r'''
int main(void){
    hud_draw_bomb_objective(9);assert(texts==1&&bars==0);
    progress=50;hud_draw_bomb_objective(9);assert(texts==2&&bars==2);
    playing=0;hud_draw_bomb_objective(9);assert(texts==2&&bars==2);
    playing=1;enabled=0;hud_draw_bomb_objective(9);assert(texts==2);
    return 0;
}
''')
