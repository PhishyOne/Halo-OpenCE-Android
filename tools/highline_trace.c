/* Offline regression probe. Read trusted cache blocks from highline_trace.py.
 * Use the game's own single-precision vector path including its 2D leaf lookup. */
#include "cseries/cseries.h"
#include "physics/collision_usage.h"
#include "physics/collision_bsp.h"
#include "physics/collision_bsp_definitions.h"
#include "physics/collisions.h"
#include <stdio.h>
#include <stdlib.h>

#undef malloc
#undef free
#undef printf
#undef fopen
int main(int argc,char **argv)
{
    struct collision_bsp bsp;
    struct tag_block *block=(struct tag_block *)&bsp;
    struct collision_bsp_test_vector_result hit;
    real_point3d start;
    real_vector3d delta;
    int sizes[]={12,16,8,8,20,12,24,16};
    int i;
    FILE *input;
    if(argc!=2) return 8;
    input=fopen(argv[1],"rb");
    if(!input) return 9;
    for(i=0;i<8;i++) {
        if(fread(&block[i].count,4,1,input)!=1 || block[i].count<0 || block[i].count>300000) return 12+i;
        block[i].definition=NULL;
        block[i].address=malloc(sizes[i]*block[i].count);
        if(!block[i].address && block[i].count) return 4;
        if(fread(block[i].address,sizes[i],block[i].count,input)!=block[i].count) return 3;
    }
    while(fread(&start,12,1,input)==1 && fread(&delta,12,1,input)==1) {
        boolean blocked=collision_bsp_test_vector(FLAG(_collision_test_front_facing_surfaces_bit),
            &bsp,0,NULL,&start,&delta,1.f,&hit);
        printf("%ld\n",blocked? hit.surface_index : -1L);
    }
    fclose(input);
    for(i=0;i<8;i++) free(block[i].address);
    return 0;
}
struct collision_bsp *global_collision_bsp;
void collision_log_start_time(LARGE_INTEGER *t) { t->QuadPart=0; }
void collision_log_end_time(short f,__int64 t) {}
void collision_log_usage(short f) {}
void display_assert(char *s,char *f,long line,boolean fatal) { abort(); }
void system_exit(long code) { abort(); }
void error(short priority,const char *format,...) { abort(); }
void *tag_block_get_element_with_size(struct tag_block const *b,long i,long s) { abort(); }
