/* The real CE converter and the engine's float flight maths. No map assets
 * are embedded; optional argv[1] inspects a local H2 Warlock source map. */
#include <assert.h>
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "cache_file_formats.h"
typedef float real;
typedef struct {float i,j,k;} real_vector3d;
struct projectile_definition {struct {float initial_velocity,final_velocity;} projectile;};
static float square_root(float x) {return sqrtf(x);}
#include "projectile_runtime.inc"
#define BASE 0x40440000U
#define PROJ 0x70726f6aU
static uint32_t get32(unsigned char const *p) {return (uint32_t)p[0]|(uint32_t)p[1]<<8|(uint32_t)p[2]<<16|(uint32_t)p[3]<<24;}
static void put32(unsigned char *p,uint32_t x) {int i;for(i=0;i<4;i++)p[i]=(unsigned char)(x>>(8*i));}
static float getf(unsigned char const *p) {uint32_t x=get32(p);float f;memcpy(&f,&x,4);return f;}
static void putf(unsigned char *p,float f) {uint32_t x;memcpy(&x,&f,4);put32(p,x);}
static void setup(unsigned char *b,size_t n,float initial,float final) {
 memset(b,0,n);put32(b,BASE+0x28);put32(b+12,1);
 put32(b+0x28,PROJ);put32(b+0x38,BASE+0x60);put32(b+0x3c,BASE+0x100);
 strcpy((char *)b+0x60,"synthetic fast bullet");
 putf(b+0x100+0x1e4,initial);putf(b+0x100+0x1e8,final);
}
static void runtime(float initial,float final) {
 struct projectile_definition p={{initial,final}};
 real_vector3d velocity={initial,0,0};
 assert(isfinite(magnitude3d(&velocity)));
 assert(isfinite(projectile_calculate_deceleration_from_distances(&p,0,100)));
 assert(initial>=128); /* crosses the observed BR's full range in one tick */
}
static void synthetic(void) {
 unsigned char b[0x500],before[sizeof(b)];
 struct custom_edition_conversion_report report;
 struct projectile_definition bad={{3.33333338e29f,3.33333329e26f}};
 real_vector3d velocity={bad.projectile.initial_velocity,0,0};
 int i;
 assert(!isfinite(magnitude3d(&velocity)));
 assert(!isfinite(projectile_calculate_deceleration_from_distances(&bad,0,100)));
 setup(b,sizeof(b),bad.projectile.initial_velocity,bad.projectile.final_velocity);
 memcpy(before,b,sizeof(b));
 assert(custom_edition_cache_convert(b,sizeof(b),"synthetic",&report)==_cache_file_status_ok);
 assert(report.projectile_velocities_limited==1);
 assert(getf(b+0x2e4)==4096&&getf(b+0x2e8)==4096);
 runtime(getf(b+0x2e4),getf(b+0x2e8));
 for(i=0;i<(int)sizeof(b);i++)if(i<0x2e4||i>=0x2ec)assert(b[i]==before[i]);
 assert(custom_edition_cache_convert(b,sizeof(b),"synthetic",&report)==_cache_file_status_ok);
 assert(report.projectile_velocities_limited==0); /* idempotent, including aliases */
 setup(b,sizeof(b),1.6666667f,.8333333f);memcpy(before,b,sizeof(b));
 assert(custom_edition_cache_convert(b,sizeof(b),"synthetic",&report)==_cache_file_status_ok);
 assert(!memcmp(b,before,sizeof(b))&&report.projectile_velocities_limited==0);
 setup(b,sizeof(b),4096,33.3333f);memcpy(before,b,sizeof(b));
 assert(custom_edition_cache_convert(b,sizeof(b),"synthetic",&report)==_cache_file_status_ok);
 assert(!memcmp(b,before,sizeof(b)));
 setup(b,sizeof(b),33.3333f,1e30f);
 assert(custom_edition_cache_convert(b,sizeof(b),"synthetic",&report)==_cache_file_status_ok);
 assert(getf(b+0x2e4)==33.3333f&&getf(b+0x2e8)==4096&&report.projectile_velocities_limited==1);
 setup(b,sizeof(b),1e30f,1e30f);put32(b+0x28,0x6a707421U);memcpy(before,b,sizeof(b));
 assert(custom_edition_cache_convert(b,sizeof(b),"synthetic",&report)==_cache_file_status_ok);
 assert(!memcmp(b,before,sizeof(b))); /* same offsets in another tag are untouched */
 setup(b,sizeof(b),1e30f,1e30f);put32(b+0x3c,BASE+sizeof(b)-0x200);memcpy(before,b,sizeof(b));
 assert(custom_edition_cache_convert(b,sizeof(b),"synthetic",&report)==_cache_file_status_ok);
 assert(!memcmp(b,before,sizeof(b))); /* truncated root must not be written */
 puts("PASS CE hitscan conversion: float overflow reproduced, finite flight restored, normal tags preserved");
}
static void real_map(char const *path) {
 unsigned char header[0x800],*b;uint32_t offset,size,count,table,i,changed=0;
 struct custom_edition_conversion_report report;
 FILE *f=fopen(path,"rb");assert(f&&fread(header,1,sizeof(header),f)==sizeof(header));
 offset=get32(header+16);size=get32(header+20);assert(size>40&&size<0x1700000);
 b=malloc(size);assert(b&&fseek(f,offset,SEEK_SET)==0&&fread(b,1,size,f)==size);fclose(f);
 count=get32(b+12);table=get32(b)-BASE;assert(table+count*32<=size);
 for(i=0;i<count;i++) {
  unsigned char *tag=b+table+i*32;uint32_t at=get32(tag+20)-BASE;
  if(get32(tag)==PROJ&&at<size&&size-at>=0x24c&&
    (getf(b+at+0x1e4)>4096||getf(b+at+0x1e8)>4096))changed++;
 }
 assert(changed>=2);
 assert(custom_edition_cache_convert(b,size,"h2_warlock",&report)==_cache_file_status_ok);
 assert(report.projectile_velocities_limited==(int)changed);
 for(i=0;i<count;i++) {
  unsigned char *tag=b+table+i*32;uint32_t at=get32(tag+20)-BASE;
  if(get32(tag)==PROJ&&at<size&&size-at>=0x24c) {
   assert(getf(b+at+0x1e4)<=4096&&getf(b+at+0x1e8)<=4096);
  }
 }
 printf("PASS original H2 Warlock tag cache: %u extreme projectile definitions bounded\n",changed);
 free(b);
}
int main(int argc,char **argv) {synthetic();if(argc>1)real_map(argv[1]);return 0;}
