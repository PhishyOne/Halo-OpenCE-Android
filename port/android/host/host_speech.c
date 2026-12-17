/* Open Mic only. One capture owner (the game thread). Delay the audio by
 * four frames so we can make a speech decision without losing the onset.
 * Never emit more packets than the normal 50 Hz microphone stream. */
#include <math.h>
#include <string.h>
#include "../../third_party/rnnoise/include/rnnoise.h"

enum { BLOCK=480, FRAME=960, HISTORY=4 };
static struct {
    DenoiseState *filter;
    float hp1,hp2,power[HISTORY];
    float audio[HISTORY][FRAME];
    int next, good, remaining, filled;
} mic;

int host_android_speech(float *frame)
{
    float block[BLOCK], score=0, energy=0;
    float *delayed,raw=0,lo,hi;
    int i,j,send;
    if (!frame) {
        if (mic.filter) {
            rnnoise_destroy(mic.filter);
            memset(&mic,0,sizeof(mic));
        }
        return 0;
    }
    if (!mic.filter) mic.filter=rnnoise_create(NULL);
    if (!mic.filter) return 0;
    delayed=mic.audio[mic.next];
    for (j=0;j<FRAME;j+=BLOCK) {
        for (i=0;i<BLOCK;i++) {
            /* Second-order 180 Hz high-pass at 48 kHz for mic rumble. */
            float x=frame[j+i],y=.9834772f*x+mic.hp1;
            mic.hp1=mic.hp2-1.9669544f*x+1.9666814f*y;
            mic.hp2=.9834772f*x-.9672275f*y;
            raw+=y*y;
            block[i]=y*32768.f;
        }
        score+=rnnoise_process_frame(mic.filter,block,block);
        for (i=0;i<BLOCK;i++) {
            float value=block[i]/32768.f;
            if (!isfinite(value)) value=0;
            if (value>1) value=1;
            if (value< -1) value= -1;
            energy+=value*value;
            frame[j+i]=delayed[j+i];
            delayed[j+i]=value;
        }
    }
    /* A steady tone can score highly on its own. Require some change
     * in the original energy envelope as well as evidence of speech. */
    mic.power[mic.next]=raw;
    lo=hi=raw;
    for (i=0;i<HISTORY;i++) {
        if (mic.power[i]<lo) lo=mic.power[i];
        if (mic.power[i]>hi) hi=mic.power[i];
    }
    mic.next=(mic.next+1)%HISTORY;
    score*=.5f;
    if (mic.filled>=HISTORY-1 && hi>lo*1.6f && score>.70f && energy>FRAME*.0025f*.0025f) {
        if (mic.good<2) mic.good++;
    } else mic.good=0;
    if (mic.good>=2 || (mic.remaining && hi>lo*1.22f && score>.44f && energy>FRAME*.002f*.002f))
        mic.remaining=HISTORY+12;
    send=mic.remaining>0 && mic.filled==HISTORY;
    if (mic.remaining) mic.remaining--;
    if (mic.filled<HISTORY) mic.filled++;
    return send;
}
