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
    {"follow",4},
    {"stick with me",4},
    {"stay with me",4},
    {"on me",4},
    {"cover me",4},
    {"watch my back",4},
    {"form up",4},
    {"hold",5},
    {"stay put",5},
    {"hold your ground",5},
    {"guard this spot",5},
    {"defend here",5},
    {"stay put here",5},
    {"cancel",6},
    {"cancel order",6},
    {"stand down",6},
    {"return to duty",6},
    {"disregard",6},
    {"break off",6},
    {"get in",7},
    {"hop in",7},
    {"mount up",7},
    {"load up",7},
    {"jump in",7},
    {"all aboard",7},
    {"board",7},
    {"climb in",7},
    {"ride with me",7},
    {"get in the warthog",7},
    {"get in my warthog",7},
    {"get in the war hog",7},
    {"get in my war hog",7},
    {"get in the hog",7},
    {"get in my hog",7},
    {"get in the vehicle",7},
    {"get in my vehicle",7},
    {"get in the jeep",7},
    {"get in my jeep",7},
    {"get in the truck",7},
    {"get in my truck",7},
    {"get in the warthog with me",7},
    {"get into the warthog",7},
    {"board the warthog",7},
    {"get on the gun",8},
    {"man the gun",8},
    {"take the gun",8},
    {"get on the turret",8},
    {"take the turret",8},
    {"man the turret",8},
    {"gunner",8},
    {"take gunner",8},
    {"get on the machine gun",8},
    {"use the gun",8},
    {"take the gunner seat",8},
    {"be my gunner",8},
    {"cover the rear",8},
    {"get on the warthog gun",8},
    {"get in the gunner seat",8},
    {"get on the back",8},
    {"ride shotgun",9},
    {"shotgun",9},
    {"passenger",9},
    {"take the passenger seat",9},
    {"get in the passenger seat",9},
    {"ride passenger",9},
    {"get in the front",9},
    {"drive",10},
    {"you drive",10},
    {"take the wheel",10},
    {"take the driver seat",10},
    {"get in the driver seat",10},
    {"get in the drivers seat",10},
    {"drive the vehicle",10},
    {"drive the warthog",10},
    {"drive the war hog",10},
    {"drive the hog",10},
    {"drive the jeep",10},
    {"drive the truck",10},
    {"get out",11},
    {"hop out",11},
    {"jump out",11},
    {"dismount",11},
    {"bail out",11},
    {"exit",11},
    {"unload",11},
    {"get off the gun",11},
    {"get off the turret",11},
    {"leave the vehicle",11},
    {"get out of the warthog",11},
    {"get out of my warthog",11},
    {"get out of the war hog",11},
    {"get out of my war hog",11},
    {"get out of the hog",11},
    {"get out of my hog",11},
    {"get out of the vehicle",11},
    {"get out of my vehicle",11},
    {"get out of the jeep",11},
    {"get out of my jeep",11},
    {"get out of the truck",11},
    {"get out of my truck",11},
    {"exit the warthog",11},
    {"stop the vehicle",12},
    {"stop driving",12},
    {"pull over",12},
    {"hit the brakes",12},
    {"halt",12},
    {"stop",12},
    {"move out",13},
    {"roll out",13},
    {"go go go",13},
    {"start driving",13},
    {"keep driving",13},
    {"drive on",13},
    {"keep going",13},
    {"come here",14},
    {"get over here",14},
    {"come to me",14},
    {"rally on me",14},
    {"regroup",14},
    {"regroup on me",14},
    {"fall back to me",14},
    {"return to me",14},
    {"move up",15},
    {"advance",15},
    {"push forward",15},
    {"go forward",15},
    {"move forward",15},
    {"push up",15},
    {"go ahead",15},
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
                if(!text[n]) return (i+1)*16;
                if(text[n]==' ') for(j=0;radio_phrases[j].phrase;j++)
                    if(!strcmp(text+n+1,radio_phrases[j].phrase))
                        return (i+1)*16+radio_phrases[j].intent;
            }
            p+=n;
            if(*p) p++;
        }
    }
    return 0;
}
