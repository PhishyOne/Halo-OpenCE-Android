/* Included by network_voice.c on the Android host. Use the ordinary voice
 * downlink and mixer for each answer. No new packet or guest-side command. */
#include "bots.h"
#include "interface/hud_messaging.h"
#include "radio_codes.h"
#include "vip.h"
#include "../../third_party/opus/include/opus.h"
extern int host_android_radio(int op, int value, void *buffer, const unsigned char *roster);

struct radio_channel {
    OpusDecoder *decoder;
    long machine,buffered,talking,floor;
    unsigned long last;
    short pre[1280];
};

static struct {
    boolean enabled, sending, pending, overflow;
    long caller, caller_unit, machine, team;
    long lives[BOTS_MAXIMUM], speaker, speaker_unit;
    byte roster[BOTS_MAXIMUM];
    long used, quiet, offset, length;
    unsigned long last, submitted, next, human, cooldown;
    word sequence[VOICE_MACHINES];
    struct radio_channel stream[VOICE_MAXIMUM_TALKERS];
    short pcm[64000];
    byte clip[4096];
} radio;

static boolean radio_bot(long machine)
{
    struct network_game *game=network_game_get_game();
    return game && bots_machine_is_bot(machine) &&
        (network_game_is_splitscreen_local() || game->machines[machine].machine_index == NONE);
}

static boolean radio_route(struct player_datum *from, struct player_datum *to)
{
    return from && to && from->team_index==to->team_index &&
        distributed_living_unit(from)!=NONE && distributed_living_unit(to)!=NONE &&
        voice_route_between(from,to)!=_voice_route_none;
}

static void radio_clear(void)
{
    if (radio.used) csmemset(radio.pcm,0,radio.used*sizeof(short));
    radio.used=radio.quiet=0;
    radio.overflow=FALSE;
}

static boolean radio_begin(long machine, struct player_datum **players)
{
    long i, count=0;
    struct player_datum *from=players[machine];
    if (!from || distributed_living_unit(from)==NONE ||
        !voice_machine_player(machine,&radio.caller)) return FALSE;
    csmemset(radio.roster,0,sizeof(radio.roster));
    for (i=bots_first_machine();i<VOICE_MACHINES;i++) {
        long slot=i-bots_first_machine();
        if (radio_bot(i) && radio_route(from,players[i])) {
            radio.roster[slot]=1;
            radio.lives[slot]=players[i]->unit_index;
            count++;
        }
    }
    if (!count) return FALSE;
    radio.machine=machine;
    radio.caller_unit=from->unit_index;
    radio.team=from->team_index;
    return TRUE;
}

/* One decoder per current talker. A latched MIC sends packets even in
 * silence. Keep 80 ms of the onset, but do not reserve the floor for it. */
static struct radio_channel *radio_stream(long machine,unsigned long now)
{
    struct radio_channel *idle=NULL;
    int i;
    for (i=0;i<VOICE_MAXIMUM_TALKERS;i++) {
        struct radio_channel *c=&radio.stream[i];
        if (c->decoder && c->machine==machine) {
            if (now-c->last<500) return c;
            idle=c;
            break;
        }
        if (!idle && (!c->decoder || now-c->last>=500)) idle=c;
    }
    if (idle) {
        if (!idle->decoder) idle->decoder=opus_decoder_create(16000,1,NULL);
        else opus_decoder_ctl(idle->decoder,OPUS_RESET_STATE);
        if (!idle->decoder) return NULL;
        idle->machine=machine;
        idle->buffered=idle->talking=0;
        idle->floor=90;
    }
    return idle;
}

static void radio_input(long machine,struct player_datum **players,byte const *packet,
    long length,unsigned long now)
{
    struct radio_channel *c;
    short frame[320];
    long i,level=0;
    boolean speech,started;
    if (!radio.enabled || radio.sending || voice_muted[machine] || radio_bot(machine)) return;
    c=radio_stream(machine,now);
    if (!c) return;
    c->last=now;
    if (opus_decode(c->decoder,packet,(int)length,frame,320,0)!=320) {
        if (machine==radio.machine && radio.used) radio.overflow=TRUE;
        c->buffered=c->talking=0;
        return;
    }
    for (i=0;i<320;i++) {
        long v=frame[i];
        level+=v<0?-v:v;
    }
    level/=320;
    speech=level>135 && level>c->floor*2;
    if (!speech) c->floor=(c->floor*15+level+8)/16;
    if (!speech) c->talking=0;
    else if (c->talking<3) c->talking++;
    if (c->talking>=2) {
        radio.human=now;
        if (radio.length) radio.length=0;
    }
    if (radio.pending || radio.length || (radio.cooldown && (long)(radio.cooldown-now)>0)) {
        c->buffered=0;
        return;
    }
    started=radio.used || radio.overflow;
    if (started && machine!=radio.machine) {
        c->buffered=0;
        return;
    }
    if (!started) {
        if (c->buffered==1280) {
            for (i=0;i<960;i++) c->pre[i]=c->pre[i+320];
            c->buffered=960;
        }
        if (c->talking<2) {
            csmemcpy(c->pre+c->buffered,frame,sizeof(frame));
            c->buffered+=320;
            return;
        }
        if (!radio_begin(machine,players)) { c->buffered=0;return; }
        radio.used=c->buffered;
        csmemcpy(radio.pcm,c->pre,c->buffered*sizeof(short));
        c->buffered=0;
    }
    radio.last=now;
    if (speech) radio.quiet=0;
    else radio.quiet++;
    if (radio.used+320>64000) radio.overflow=TRUE;
    if (!radio.overflow) {
        csmemcpy(radio.pcm+radio.used,frame,sizeof(frame));
        radio.used+=320;
    }
}

static boolean radio_current(long machine,long *bot_index)
{
    long caller;
    struct player_datum *p=voice_machine_player(radio.machine,&caller);
    struct player_datum *b=voice_machine_player(machine,bot_index);
    return p && b && radio_bot(machine) && !radio_bot(radio.machine) &&
        p->team_index==radio.team && caller==radio.caller && p->unit_index==radio.caller_unit &&
        b->unit_index==radio.speaker_unit && !voice_muted[radio.machine] &&
        !voice_machine_muted_for_everyone(radio.machine) && radio_route(p,b);
}

static void radio_reply(int slot,int clip,unsigned long now)
{
    radio.speaker_unit=radio.lives[slot];
    radio.length=host_android_radio(3,clip,radio.clip,NULL);
    radio.speaker=bots_first_machine()+slot;
    radio.offset=0;
    radio.next=now;
    /* Reserve the floor for the actual clip plus a short echo tail.
     * A fixed long lockout used to swallow the next teammate's name. */
    radio.cooldown=now+220;
}

/* Local to the person hosting. Never expose another player's orders. */
static void radio_notice(wchar_t const *message)
{
    if (radio.machine==network_game_client_get_local_machine_index())
        hud_print_message(0,message);
}

static void radio_confirm(long index,wchar_t const *suffix)
{
    struct player_datum *p=player_try_and_get(index);
    wchar_t line[64];
    int i=0;
    if (!p || !p->name[0]) return;
    for (;i<11 && p->name[i];i++) line[i]=p->name[i];
    while (i<63 && *suffix) line[i++]=*suffix++;
    line[i]=0;
    radio_notice(line);
}

static void radio_explain(int problem)
{
    switch (problem) {
    case RADIO_OTHER_LEADER: radio_notice(L"Already in another squad"); break;
    case RADIO_OTHER_ORDER: radio_notice(L"Taking orders from another player"); break;
    case RADIO_DUTY: radio_notice(L"Objective duty blocks this order"); break;
    case RADIO_SEATED: radio_notice(L"Already aboard. Order a dismount first"); break;
    case RADIO_NO_HOG: radio_notice(L"Move closer to a Warthog"); break;
    case RADIO_DISABLED: radio_notice(L"Bot seats or driving disabled"); break;
    case RADIO_OCCUPIED: radio_notice(L"Driver seat occupied"); break;
    case RADIO_DISTANCE: radio_notice(L"Too far from the Warthog"); break;
    case RADIO_RESERVED: radio_notice(L"Another bot has claimed that seat"); break;
    case RADIO_DRIVER_LIMIT: radio_notice(L"Bot driver limit reached"); break;
    case RADIO_FLIPPED: radio_notice(L"Flip the Warthog first"); break;
    case RADIO_SEAT_BLOCKED: radio_notice(L"Seat blocked or unavailable"); break;
    case RADIO_NO_MARK: radio_notice(L"Aim at nearby ground and hold aim"); break;
    case RADIO_NO_ROUTE: radio_notice(L"No route to that spot"); break;
    case RADIO_WRONG_DRIVER: radio_notice(L"Give that order to the driver"); break;
    case RADIO_BOARDING: radio_notice(L"Wait for the driver to board"); break;
    case RADIO_MOVING: radio_notice(L"Stop before switching seats"); break;
    default: radio_notice(L"Order heard but unavailable"); break;
    }
}

static int radio_squad_line(int request)
{
    switch (request) {
    case 1: return RADIO_LINE_CHECK;
    case 4: return RADIO_LINE_FORM;
    case 7: return RADIO_LINE_BOARD;
    case RADIO_SPREAD: return RADIO_LINE_SPREAD;
    case RADIO_DEFEND: return RADIO_LINE_DEFEND;
    case RADIO_DISBAND: return RADIO_LINE_DISBAND;
    default: return request<7 ? request+8 : request+11;
    }
}

/* Revalidate every addressee against the roster when speech began. Pick
 * one responder after dispatch. Do not enqueue a reply per participant. */
static void radio_squad_answer(int request,unsigned long now)
{
    int slot,first=-1,speaker=-1,members=0,accepted=0,phrase;
    long index,machine,indices[BOTS_MAXIMUM];
    int slots[BOTS_MAXIMUM],ranks[BOTS_MAXIMUM],count=0,i,rank,problem=0;
    if (!radio_group_command(request)) return;
    for (slot=0;slot<BOTS_MAXIMUM;slot++) {
        machine=bots_first_machine()+slot;
        if (!radio.roster[slot] || !voice_machine_valid(machine)) continue;
        if (!voice_machine_player(machine,&index) ||
            !bots_radio_member(slot,index,radio.caller)) continue;
        radio.speaker_unit=radio.lives[slot];
        if (!radio_current(machine,&index) || voice_machine_muted_for_everyone(machine)) continue;
        if (first<0) first=slot;
        if (request==10) {
            rank=bots_radio_driver_rank(slot,radio.caller);
            if (rank<0) continue;
            for (i=count;i>0 && ranks[i-1]>rank;i--) {
                ranks[i]=ranks[i-1];
                slots[i]=slots[i-1];
                indices[i]=indices[i-1];
            }
            ranks[i]=rank;
            slots[i]=slot;
            indices[i]=index;
            count++;
            continue;
        }
        if (request==1 || request==RADIO_DISBAND ||
            bots_radio_group_order(slot,index,radio.caller,(short)request,members)) {
            if (speaker<0) speaker=slot;
            accepted++;
        }
        if (!accepted && !problem) problem=bots_radio_problem(slot);
        members++;
    }
    if (first<0) {
        radio_notice(L"No squad members in radio contact");
        return;
    }
    if (request==10) {
        members=1;
        if (!count) problem=RADIO_NO_HOG;
        for (i=0;i<count;i++) {
            if (bots_radio_group_order(slots[i],indices[i],radio.caller,10,0)) {
                speaker=slots[i];
                radio_confirm(indices[i],L" assigned to drive");
                accepted=1;
                break;
            }
            if (!problem) problem=bots_radio_problem(slots[i]);
        }
    }
    if (!accepted) radio_explain(problem);
    if (request==RADIO_DISBAND) bots_radio_disband(radio.caller);
    if (speaker<0) speaker=first;
    phrase=!accepted ? 15 : accepted<members ? RADIO_LINE_PARTIAL : radio_squad_line(request);
    radio_reply(speaker,127+phrase*6+speaker%6,now);
}

static void radio_answer(int response,unsigned long now)
{
    int slot=response/RADIO_STRIDE-1, request=response%RADIO_STRIDE, clip, phrase=0;
    long index,machine=bots_first_machine()+slot;
    real_point3d a,b;
    real distance;
    if (slot==RADIO_GROUP_SLOT) {
        radio_squad_answer(request,now);
        return;
    }
    if (request>RADIO_MEMBER || slot<0 || slot>=BOTS_MAXIMUM || !voice_machine_valid(machine) || !radio.roster[slot]) return;
    radio.speaker_unit=radio.lives[slot];
    if (!radio_current(machine,&index) || voice_machine_muted_for_everyone(machine)) return;
    if (request==1) phrase=(int)((now/100)%4);
    if (request==2) {
        if (vip_player_is_vip(index)) phrase=vip_bot_evading(index)?11:vip_bot_waiting(index)?10:9;
        else phrase=object_get(radio.speaker_unit)->object.parent_object_index!=NONE?16:17;
    }
    if (request==3) {
        object_get_origin(radio.caller_unit,&a);
        object_get_origin(radio.speaker_unit,&b);
        distance=distance3d(&a,&b);
        phrase=b.z>a.z+2?7:b.z<a.z-2?8:distance<3?4:distance<12?5:6;
    }
    if (request>=RADIO_JOIN)
        phrase=bots_radio_assignment(slot,index,radio.caller,(short)request);
    else if (request>=4) phrase=bots_radio_order(slot,index,radio.caller,(short)request)? (request<7 ? request+8 : request+11) : 15;
    if (phrase==15) radio_explain(bots_radio_problem(slot));
    else if (phrase==RADIO_LINE_JOIN) radio_confirm(index,L" is in your squad");
    else if (phrase==RADIO_LINE_LEAVE) radio_confirm(index,L" left your squad");
    else if (request==10) radio_confirm(index,L" assigned to drive");
    else if (request==19) radio_confirm(index,L" moving to mark");
    clip=request==0 ? slot : 127+phrase*6+slot%6;
    radio_reply(slot,clip,now);
}

static void radio_update(unsigned long now)
{
    int result=-1,burst=0;
    long index;
    if (voice_host() && voice_network_game() && !voice_in_lobby() && game_engine &&
        game_engine_running() && game_engine_has_teams() && voice_settings_heard &&
        voice_settings.mode!=_voice_mode_off &&
        (network_game_is_splitscreen_local() || !config_boolean("network.online")) &&
        (network_game_is_splitscreen_local()?bots_wanted_count():bots_system_link_wanted_count())>0)
        result=host_android_radio(0,0,NULL,NULL);
    if (result<0) {
        if (radio.enabled) {
            host_android_radio(2,0,NULL,NULL);
            for (burst=0;burst<VOICE_MAXIMUM_TALKERS;burst++)
                if (radio.stream[burst].decoder) opus_decoder_destroy(radio.stream[burst].decoder);
            csmemset(&radio,0,sizeof(radio));
        }
        return;
    }
    radio.enabled=TRUE;
    if (radio.pending && now-radio.submitted>3500) {
        host_android_radio(2,0,NULL,NULL);
        radio.pending=FALSE;
    }
    if (result && radio.pending) {
        radio.pending=FALSE;
        if (result==RADIO_UNCLEAR && now-radio.human>=200)
            radio_notice(L"Radio unclear. Repeat the name and order");
        else if (result>1 && now-radio.human>=200) radio_answer(result,now);
    }
    if ((radio.used || radio.overflow) && (now-radio.last>=240 || radio.quiet>=20)) {
        if (!radio.overflow && radio.used>=2560 && host_android_radio(1,radio.used,radio.pcm,radio.roster)>0) {
            radio.pending=TRUE;
            radio.submitted=now;
        }
        radio_clear();
    }
    if (!radio.length) return;
    if (now-radio.human<200 || (long)(now-radio.next)>350 ||
        !radio_current(radio.speaker,&index)) { radio.length=0;return; }
    while (radio.length && (long)(now-radio.next)>=0 && burst++<4) {
        int size=radio.clip[radio.offset++];
        if (!size || radio.offset+size>=radio.length) { radio.length=0;break; }
        radio.sending=TRUE;
        voice_host_relay(radio.speaker,radio.sequence[radio.speaker]++,radio.clip+radio.offset,size);
        radio.sending=FALSE;
        radio.offset+=size;
        radio.next+=20;
        /* Never listen to the tail of our own reply via a hot speaker. */
        if ((long)(radio.cooldown-now)<220) radio.cooldown=now+220;
    }
}
