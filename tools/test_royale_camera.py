"""Exercise the actual insertion camera: aircraft framing, orbit and exit."""
from pathlib import Path
import os
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


def camera_source():
    source = (ROOT/'port/linux/game/battle_royale_flight.c').read_text()
    start = source.index('boolean battle_royale_insertion_camera(')
    end = source.index('{', start)+1
    depth = 1
    while depth:
        depth += (source[end] == '{')-(source[end] == '}')
        end += 1
    return source[start:end]


FIXTURE = r'''
#include <math.h>
#include <string.h>
#include <stdio.h>
#include <stdlib.h>
typedef int boolean;
typedef float real;
typedef union { struct {float x,y,z;}; float n[3]; } real_point3d;
typedef struct {float i,j,k;} real_vector3d;
typedef struct {float yaw,pitch;} real_euler_angles2d;
#define MAXIMUM_LOCAL_PLAYERS 4
#define TRUE 1
#define FALSE 0
#define NONE -1
#define ABOARD 1
#define FLAG(i) (1u<<(i))
#define TEST_FLAG(v,i) ((v)&FLAG(i))
#define PIN(v,lo,hi) fminf(fmaxf((v),(lo)),(hi))
#define DEGREES_TO_RADIANS(d) ((d)*.01745329252f)
#define csmemset memset
#define square_root sqrtf
#define NUMBER_OF_OBSERVER_COMMAND_PARAMETERS 8
enum { _object_dead_bit, _observer_command_valid_bit,
       _observer_command_force_time_bit, _observer_command_ignore_obstructions_bit,
       _observer_time_valid_bit, _observer_time_force_bit };
struct object_datum { struct {real_point3d position;} object; } ship;
struct unit_datum {struct {long parent_object_index; unsigned damage_flags;
    real_point3d position; real_vector3d forward;} object;} rider;
struct player_datum {long unit_index;} player = {1};
struct structure_bsp {union {struct {float x[2],y[2],z[2];};float n[6];} world_bounds;} bsp;
struct observer_command {real_point3d focus_position;real_vector3d forward,up;
    float field_of_view;unsigned flags,parameter_flags[8];};
real_euler_angles2d player_control_port_debug_facing[4];
static int aboard=1,ready=1;
static real_vector3d flight_heading;
static long local_player_get_player_index(short local){return local;}
static struct player_datum *player_get(long index){(void)index;return &player;}
static int battle_royale_rider_state(long index){(void)index;return aboard;}
static struct unit_datum *unit_try_and_get(long index){return index==1?&rider:NULL;}
static struct object_datum *object_try_and_get(long index){return index==2?&ship:NULL;}
static boolean battle_royale_camera_heading(real_vector3d *h){*h=flight_heading;return ready;}
static struct structure_bsp *global_structure_bsp_get(void){return &bsp;}
static void vector3d_from_euler_angles2d(real_vector3d *v, const real_euler_angles2d *a){
    v->i=cosf(a->yaw)*cosf(a->pitch);v->j=sinf(a->yaw)*cosf(a->pitch);v->k=sinf(a->pitch);
}
static void observer_up_from_forward(const real_vector3d *f,real_vector3d *up){
    float h=hypotf(f->i,f->j);up->i=-f->i*f->k/h;up->j=-f->j*f->k/h;up->k=h;
}
CAMERA_SOURCE
static void check(int ok,const char *why){if(!ok){fprintf(stderr,"%s\n",why);exit(1);}}
static void reset(void){struct observer_command c;aboard=0;battle_royale_insertion_camera(0,&c);aboard=1;
    memset(player_control_port_debug_facing,0,sizeof(player_control_port_debug_facing));}
static void framed(struct observer_command *c){
    float x=ship.object.position.x-c->focus_position.x,y=ship.object.position.y-c->focus_position.y;
    float z=ship.object.position.z-c->focus_position.z;
    float depth=x*c->forward.i+y*c->forward.j+z*c->forward.k;
    float vertical=x*c->up.i+y*c->up.j+z*c->up.k;
    float side=-x*c->forward.j+y*c->forward.i;
    check(depth>0,"Pelican is behind camera");
    check(fabsf(side/depth)<tanf(c->field_of_view/2),"Pelican outside horizontal view");
    check(fabsf(vertical/depth)<tanf(c->field_of_view/2)/2.2f,"Pelican outside narrow phone view");
    check(vertical>0,"Pelican should frame above center, leaving island below");
    check(hypotf(x,y)>4,"camera intersects hull");
}
int main(void){
    int i;struct observer_command c;
    rider.object.parent_object_index=2;rider.object.forward.i=1;
    ship.object.position.z=165;
    for(i=0;i<6;i++)bsp.world_bounds.n[i]=(i%2)?1500:-1500;
    for(i=0;i<16;i++){
        float angle=i*.3926990817f;
        reset();flight_heading=(real_vector3d){cosf(angle),sinf(angle),0};
        check(battle_royale_insertion_camera(0,&c),"aboard view missing");framed(&c);
        player_control_port_debug_facing[0].yaw=1.2f;
        check(battle_royale_insertion_camera(0,&c),"orbit view missing");framed(&c);
    }
    reset();flight_heading=(real_vector3d){1,0,0};ship.object.position.x=-1490;
    check(battle_royale_insertion_camera(0,&c),"edge view missing");framed(&c);
    ship.object.position.x=0;reset();ready=0;battle_royale_insertion_camera(0,&c);
    ready=1;flight_heading=(real_vector3d){0,1,0};battle_royale_insertion_camera(0,&c);
    check(c.focus_position.y<ship.object.position.y-20,"guest retained facing before route arrived");
    framed(&c);
    aboard=0;check(!battle_royale_insertion_camera(0,&c),"camera remained after jump");
    check(!battle_royale_insertion_camera(-1,&c)&&!battle_royale_insertion_camera(4,&c),"invalid local seat");
    puts("Insertion camera: 16 flight headings, orbit, boundary, guest route and exit pass");
    return 0;
}
'''


class RoyaleCameraTest(unittest.TestCase):
    def compile_run(self, code):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder)/'camera.c'
            binary = Path(folder)/'camera'
            source.write_text(FIXTURE.replace('CAMERA_SOURCE', code))
            subprocess.run([os.environ.get('CC','cc'),'-std=c99','-Wall','-Wextra','-Werror',
                            str(source),'-lm','-o',str(binary)], check=True, capture_output=True)
            return subprocess.run([str(binary)], capture_output=True, text=True)

    def test_aircraft_remains_in_view(self):
        result = self.compile_run(camera_source())
        self.assertEqual(result.returncode, 0, result.stderr)
        print(result.stdout.strip())

    def test_forward_camera_negative_control(self):
        code = camera_source().replace('-=24.f*heading.i-7.f*side.i', '+=35.f*heading.i+18.f*side.i')
        code = code.replace('-=24.f*heading.j-7.f*side.j', '+=35.f*heading.j+18.f*side.j')
        result = self.compile_run(code)
        self.assertNotEqual(result.returncode, 0)

    def test_late_route_negative_control(self):
        code = camera_source().replace('active[local]=heading_ready;', 'active[local]=TRUE;')
        result = self.compile_run(code)
        self.assertNotEqual(result.returncode, 0)


if __name__ == '__main__':
    unittest.main()
