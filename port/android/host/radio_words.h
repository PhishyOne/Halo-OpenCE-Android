/* The model's dictionary does not include every spelling. Each alternative
   here still selects exactly one roster slot. No fuzzy name matching. */
#include <string.h>
#include <stdio.h>

static const char *const radio_names[] = {
		"johnson", "jenkins", "mendoza", "bis sent tea|be sent tea|vincent|bis", "stacker", "pulaski|paul ask key",
		"chips", "kojo|co joe", "raleigh|raw lee", "riley", "wellesley|wells lee", "hall",
		"fitzgerald|fitz", "locklear|lock clear", "mitchell", "baker", "hunter", "cooper",
		"walker", "tucker", "miller", "parker", "carter", "morgan",
		"murphy", "logan", "oscar", "anderson", "sierra", "delta",
		"jackson", "lewis", "adams", "nelson", "watson", "harris",
		"jordan", "taylor", "wilson", "sanders", "franklin", "gibson",
		"griffin", "austin", "denver", "dallas", "boston", "hudson",
		"lincoln", "mason", "phoenix", "romeo", "tango", "bravo",
		"archer", "bishop", "ranger", "atlas", "rocket", "diesel",
		"raven", "falcon", "cobra", "wolf", "lucky", "frost",
		"sebastian", "bandit", "maverick", "viper", "scout", "cowboy",
		"pilot", "rocky", "rebel", "ninja", "fox", "panda",
		"shark", "viking", "rookie", "brady", "tyson", "kelly",
		"grant", "miles", "walter", "henry", "max", "simon",
		"scott", "davis", "perry", "bailey", "warren", "murray",
		"clark", "collins", "gordon", "campbell", "dawson", "brooks",
		"bryant", "palmer", "hoffman", "porter", "lawson", "marshall",
		"ellis", "howard", "stone", "spencer", "chase", "sullivan",
		"foster", "willis", "fisher", "dixon", "turner", "jones",
		"garcia", "oliver", "james", "andrew", "daniel", "felix",
		"lucas",
};

static const struct { const char *phrase; int intent; } radio_phrases[] = {
    {"radio check",1},{"do you copy",1},{"are you there",1},{"sound off",1},
    {"report in",1},{"check in",1},{"you there",1},{"come in",1},
    {"status",2},{"report",2},{"status report",2},{"what is your status",2},
    {"where are you",3},{"where you",3},{"position",3},{"location",3},{"where you at",3},
    {"follow me",4},{"with me",4},{"come with me",4},
    {"hold here",5},{"hold position",5},{"wait here",5},{"stay here",5},
    {"as you were",6},{"carry on",6},{"never mind",6},{"resume",6},
    {NULL,0}
};

static int radio_grammar(char *out, size_t size, const unsigned char *allowed)
{
    int i,n=snprintf(out,size,"[\"[unk]\",\"hey\"");
    for(i=0;i<127;i++) if(allowed[i]) {
        const char *p=radio_names[i];
        while(*p) {
            size_t len=strcspn(p,"|");
            if(n<0 || (size_t)n>=size) return 0;
            n+=snprintf(out+n,size-n,",\"%.*s\"",(int)len,p);
            p+=len;
            if(*p) p++;
        }
    }
    for(i=0;radio_phrases[i].phrase;i++) {
        if(n<0 || (size_t)n>=size) return 0;
        n+=snprintf(out+n,size-n,",\"%s\"",radio_phrases[i].phrase);
    }
    if(n<0 || (size_t)n+2>size) return 0;
    strcpy(out+n,"]");
    return 1;
}

/* Exactly one address and at most one understood request. Zero means silence. */
static int radio_parse(const char *text,const unsigned char *allowed)
{
    int i,j;
    if(!strncmp(text,"hey ",4)) text+=4;
    if(strstr(text,"[unk]")) return 0;
    for(i=0;i<127;i++) if(allowed[i]) {
        const char *p=radio_names[i];
        while(*p) {
            size_t n=strcspn(p,"|");
            if(!strncmp(p,text,n)) {
                if(!text[n]) return (i+1)*8;
                if(text[n]==' ') for(j=0;radio_phrases[j].phrase;j++)
                    if(!strcmp(text+n+1,radio_phrases[j].phrase))
                        return (i+1)*8+radio_phrases[j].intent;
            }
            p+=n;
            if(*p) p++;
        }
    }
    return 0;
}
