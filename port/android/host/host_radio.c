/* Android process side. A single background worker owns the recognizer.
 * The guest submits bounded PCM turns and polls without waiting on inference.
 * Only immutable game assets are read from disk. No transcripts are logged. */
#include <pthread.h>
#include <stdatomic.h>
#include <stdlib.h>
#include <stdint.h>
#include <dlfcn.h>
#include "radio_words.h"

#define MAX_SAMPLES 64000
#define CLIPS (127+RADIO_LINE_COUNT*6)
static const unsigned char *line[CLIPS];
static int line_size[CLIPS];
static atomic_int requested, foreground, ready;
static pthread_mutex_t lock = PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t available = PTHREAD_COND_INITIALIZER;
static short samples[MAX_SAMPLES];
static unsigned char eligible[127];
static int count, outcome;
static unsigned generation;

static int load_lines(const unsigned char *data, size_t length)
{
    int i;
    for(i=0;i<CLIPS;i++) {
        uint32_t n,j;
        if(length<5) return 0;
        memcpy(&n,data,4);
        data+=4; length-=4;
        if(n<3 || n>4096 || n>length || data[n-1]) return 0;
        for(j=0;j<n-1;) {
            int size=data[j++];
            if(!size || size>50 || size>n-1-j) return 0;
            j+=size;
        }
        line[i]=data;
        line_size[i]=(int)n;
        data+=n;length-=n;
    }
    return length==0;
}

/* 0 poll, 1 submit, 2 invalidate, 3 copy one validated Opus clip.
 * The caller owns the turn's identity and revalidates it in game. */
int host_android_radio(int op,int value,void *buffer,const unsigned char *roster)
{
    int result=0;
    if(op==0 && !atomic_load(&requested)) atomic_store(&requested,1);
    if(!atomic_load(&ready)) return -1;
    if(op!=2 && !atomic_load(&foreground)) return -1;
    if(op==3) {
        if(value<0 || value>=CLIPS || !buffer) return 0;
        memcpy(buffer,line[value],line_size[value]);
        return line_size[value];
    }
    pthread_mutex_lock(&lock);
    if(op==2) {
        generation++;
        outcome=0;
        if(count) memset(samples,0,count*sizeof(short));
        count=0;
    } else if(op==1 && buffer && roster && value>0 && value<=MAX_SAMPLES && !count && !outcome) {
        memcpy(samples,buffer,value*sizeof(short));
        memcpy(eligible,roster,127);
        count=value;
        result=1;
        pthread_cond_signal(&available);
    } else if(op==0) {
        result=outcome;
        outcome=0;
    }
    pthread_mutex_unlock(&lock);
    return result;
}

/* Input is Vosk's own JSON from a fixed lowercase vocabulary. Accept a
 * complete high-confidence name and reject unknown or partial phrases. */
static int radio_result(const char *json,const unsigned char *roster)
{
    const char *p,*end;
    double confidence;
    char text[128];
    int code,words=0;
    if(!json || !(p=strstr(json,"\"text\"")) || !(p=strchr(p,':')) ||
       !(p=strchr(p,'"')) || !(end=strchr(++p,'"')) || end-p>=sizeof(text)) return 0;
    memcpy(text,p,end-p);
    text[end-p]=0;
    code=radio_parse(text,roster);
    if(!code) return 0;
    p=json;
    while((p=strstr(p,"\"conf\""))!=NULL) {
        if(!(p=strchr(p,':')) || sscanf(++p,"%lf",&confidence)!=1) return 0;
        if(!(confidence>=(code%RADIO_STRIDE>=4 ? .78 : .50)))
            return code%RADIO_STRIDE>=4 ? RADIO_UNCLEAR : 0;
        words++;
    }
    return words ? code : 0;
}

/* A clipped suffix changes "drive there" into "drive". If substantial
 * speech continues after the final word, ask again instead of acting on
 * a prefix. Use a relative threshold and ignore short decoder tails. */
static int radio_complete(const char *json,const unsigned char *roster,const short *pcm,int n)
{
    const char *p=json;
    double end=0;
    int code=radio_result(json,roster),i,j,peak=0,loud=0;
    if(code<RADIO_STRIDE || code%RADIO_STRIDE<4) return code;
    while((p=strstr(p,"\"end\""))!=NULL) {
        if(!(p=strchr(p,':')) || sscanf(++p,"%lf",&end)!=1) return RADIO_UNCLEAR;
    }
    if(!(end>0 && end<=4.5)) return RADIO_UNCLEAR;
    for(i=0;i+320<=n;i+=320) {
        int level=0;
        for(j=0;j<320;j++) level+=abs((int)pcm[i+j]);
        level/=320;
        if(i<(int)(end*16000)+1920) {
            if(level>peak) peak=level;
        } else if(level>260 && level>peak/5) {
            if(++loud>=4) return RADIO_UNCLEAR;
        } else loud=0;
    }
    return code;
}

static void *model;
static void *(*make_model)(const char *);
static void *(*recognizer)(void *,float,const char *);
static int (*accept)(void *,const short *,int);
static const char *(*final_result)(void *);
static void (*words)(void *,int),(*destroy)(void *),(*verbosity)(int);

static int load_model(const char *library,const char *path)
{
    void *lib=dlopen(library,RTLD_NOW|RTLD_LOCAL);
    if(!lib) return 0;
#define LOAD(fn,name) if(!(fn=dlsym(lib,name))) return 0
    LOAD(verbosity,"vosk_set_log_level");
    LOAD(make_model,"vosk_model_new");
    LOAD(recognizer,"vosk_recognizer_new_grm");
    LOAD(words,"vosk_recognizer_set_words");
    LOAD(accept,"vosk_recognizer_accept_waveform_s");
    LOAD(final_result,"vosk_recognizer_final_result");
    LOAD(destroy,"vosk_recognizer_free");
#undef LOAD
    verbosity(-1);
    model=make_model(path);
    return model!=NULL;
}

static int recognize(const unsigned char *roster,short *pcm,int n)
{
    char grammar[12288];
    void *rec;
    int result=0;
    static const short silence[4800];
    if(!radio_grammar(grammar,sizeof(grammar),roster)) return 0;
    rec=recognizer(model,16000.f,grammar);
    if(!rec) return 0;
    words(rec,1);
    if(accept(rec,pcm,n)>=0 && accept(rec,silence,4800)>=0)
        result=radio_complete(final_result(rec),roster,pcm,n);
    destroy(rec);
    return result;
}

#ifndef RADIO_PROBE
#include <jni.h>
JNIEXPORT jboolean JNICALL Java_com_halo_decomp_BotRadio_wanted(JNIEnv *env,jclass cls)
{
    return atomic_load(&requested) && atomic_load(&foreground);
}

JNIEXPORT void JNICALL Java_com_halo_decomp_BotRadio_active(JNIEnv *env,jclass cls,jboolean active)
{
    atomic_store(&foreground,active);
    if(!active) host_android_radio(2,0,NULL,NULL);
}

JNIEXPORT void JNICALL Java_com_halo_decomp_BotRadio_listen(JNIEnv *env,jclass cls,
    jstring path,jbyteArray bank)
{
    int length=(*env)->GetArrayLength(env,bank);
    unsigned char *data=malloc(length);
    short *turn=malloc(sizeof(samples));
    const char *dir;
    int loaded;
    if(!data || !turn) { free(data);free(turn);return; }
    (*env)->GetByteArrayRegion(env,bank,0,length,(jbyte *)data);
    dir=(*env)->GetStringUTFChars(env,path,NULL);
    loaded=dir && load_lines(data,length) && load_model("libvosk.so",dir);
    if(dir) (*env)->ReleaseStringUTFChars(env,path,dir);
    if(!loaded) { free(data);free(turn);return; }
    atomic_store(&ready,1);
    for(;;) {
        int n,answer;
        unsigned ticket;
        unsigned char roster[127];
        pthread_mutex_lock(&lock);
        while(!count) pthread_cond_wait(&available,&lock);
        ticket=generation;
        n=count;
        memcpy(turn,samples,n*sizeof(short));
        memset(samples,0,n*sizeof(short));
        memcpy(roster,eligible,sizeof(roster));
        count=0;
        pthread_mutex_unlock(&lock);
        answer=recognize(roster,turn,n);
        memset(turn,0,n*sizeof(short));
        pthread_mutex_lock(&lock);
        if(ticket==generation && atomic_load(&foreground))
            outcome=answer ? answer : 1; /* 1 means no match */
        pthread_mutex_unlock(&lock);
    }
}
#endif
