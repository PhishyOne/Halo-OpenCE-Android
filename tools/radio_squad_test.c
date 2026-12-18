/* Linked to the real parser, order handlers and reply selection in test_bot_radio.py. */
#include "port/android/host/radio_words.h"
#define bots_first_machine() 1
#define voice_machine_valid(m) ((m)>=0 && (m)<128)
#define radio_bot(m) ((m)>0 && (m)!=human)
#define voice_machine_muted_for_everyone(m) ((m)==muted)
#define object_get_origin(i,p) (*(p)=objects[i].object.position)
#define distance3d bots_distance3d
#define vip_bot_waiting(i) 0
static int voice_muted[128],muted=-1,human=-1,clips,clip_id;
static struct {
    int speaker,offset,length,next,cooldown,machine,team;
    long speaker_unit,caller,caller_unit,lives[127];
    unsigned char roster[127],clip[4096];
} radio;
static struct player_datum *voice_machine_player(long machine,long *index)
{
    *index=machine ? machine-1 : 127;
    return &players[*index];
}
static int radio_route(struct player_datum *a,struct player_datum *b)
{
    return !a->quit_out_of_game && !b->quit_out_of_game &&
        a->team_index==b->team_index && a->unit_index!=NONE && b->unit_index!=NONE;
}
static int host_android_radio(int op,int id,void *buffer,const unsigned char *roster)
{
    assert(op==3 && id>=0 && id<127+RADIO_LINE_COUNT*6);
    clips++;
    clip_id=id;
    return 32;
}
static int notices,local_machine;
#define network_game_client_get_local_machine_index() local_machine
#define hud_print_message(local,text) (++notices)
/* DISPATCH */
static int call(const char *words,int expected)
{
    int result=radio_parse(words,radio.roster);
    clips=clip_id=0;
    assert(result>1);
    radio_answer(result,2000);
    assert(clips==expected);
    if (expected) assert(radio.speaker_unit==radio.lives[radio.speaker-1]);
    return (clip_id-127)/6;
}
int main(void)
{
    struct bots_bot *b=bots_globals.bots;
    int i;
    for (i=0;i<130;i++) {
        players[i].unit_index=i;
        objects[i].object.parent_object_index=NONE;
        if (i>=127) continue;
        radio.roster[i]=1;
        b[i].player_index=b[i].unit_index=radio.lives[i]=i;
    }
    radio.caller=radio.caller_unit=127;
    call("squad form up",0);
    assert(call("jenkins join my squad",1)==RADIO_LINE_JOIN);
    assert(call("jenkins join my squad",1)==RADIO_LINE_JOIN);
    assert(call("johnson join my squad",1)==RADIO_LINE_JOIN);
    assert(call("johnson are you in my squad",1)==RADIO_LINE_JOIN);
    assert(call("mendoza are you in my squad",1)==RADIO_LINE_OUT);
    assert(!b[0].radio_order && !b[1].radio_order);
    assert(bots_radio_assignment(2,2,128,RADIO_JOIN)==RADIO_LINE_JOIN);
    assert(bots_radio_assignment(1,1,128,RADIO_JOIN)==15);
    assert(bots_radio_assignment(1,1,128,RADIO_LEAVE)==RADIO_LINE_OUT);
    assert(!bots_radio_order(1,1,128,4));
    assert(!bots_radio_group_order(2,2,127,4,0));
    assert(call("squad form up",1)==RADIO_LINE_FORM);
    assert(b[0].radio_order==4 && b[1].radio_order==4 && !b[2].radio_order);
    assert(call("squad spread out",1)==RADIO_LINE_SPREAD);
    assert(b[0].radio_point.y>3 && b[1].radio_point.y<-3);
    screened=1;
    assert(call("squad defend this position",1)==15);
    assert(b[0].radio_order==RADIO_SPREAD);
    screened=0;
    assert(call("squad defend this position",1)==RADIO_LINE_DEFEND);
    assert(b[0].radio_point.y>1 && b[1].radio_point.y<-1);
    assert(b[0].radio_until==clock_tick+30*TICKS_PER_SECOND);
    call("squad hold fire",1);
    assert(b[0].quiet_until && b[1].quiet_until && !b[2].quiet_until);
    call("squad engage",1);
    assert(!b[0].quiet_until && !b[1].quiet_until && b[1].radio_order==RADIO_DEFEND);
    /* Calls from one player cannot take a teammate from another. */
    notices=0;
    assert(call("mendoza get on my squad",1)==15);
    assert(notices==1 && bots_radio_problem(2)==RADIO_OTHER_LEADER);
    local_machine=4;
    assert(call("mendoza join up",1)==15 && notices==1);
    local_machine=0;
    assert(call("jenkins get in my squad",1)==RADIO_LINE_JOIN);
    assert(radio.cooldown==2220);
    assert(call("squad go here",1)==30);
    assert(b[0].radio_point.x==22 && b[1].radio_point.x==22);
    reachable=0;
    assert(call("johnson go here",1)==15 && bots_radio_problem(0)==RADIO_NO_ROUTE);
    assert(b[0].radio_order==RADIO_MARK && b[0].radio_point.x==22);
    reachable=1;
    objects[127].object.position.x=4;
    assert(call("johnson come here",1)==25 && b[0].radio_point.x==4);
    objects[127].object.position.x=0;
    /* Allocate one driver. A seat conflict must not erase a prior order. */
    objects[3].object.up.k=1;
    objects[3].unit.driver_object_index=NONE;
    objects[0].object.position.x=7;
    objects[1].object.position.x=2;
    players[1].name[0]='J';
    notices=0;
    assert(call("squad drive",1)==21 && radio.speaker==2 && notices==1);
    assert(call("jenkins go here",1)==15 && bots_radio_problem(1)==RADIO_BOARDING);
    assert(call("squad load up",1)==RADIO_LINE_PARTIAL && b[1].radio_order==RADIO_DRIVE);
    assert(call("johnson come here",1)==25);
    assert(b[1].radio_order==RADIO_DRIVE && b[0].radio_order==RADIO_RALLY);
    assert(call("johnson take the wheel",1)==15);
    assert(bots_radio_problem(0)==RADIO_RESERVED && b[0].radio_order==RADIO_RALLY);
    objects[1].object.parent_object_index=3;
    objects[3].unit.driver_object_index=1;
    assert(call("jenkins stop",1)==23 && b[1].radio_order==RADIO_STOP);
    assert(call("squad drive",1)==21 && b[1].radio_order==RADIO_ROLL);
    assert(call("johnson drive",1)==15 && bots_radio_problem(0)==RADIO_OCCUPIED);
    assert(call("jenkins go here",1)==30 && radio_driving_to_mark(b+1,3,clock_tick));
    assert(!radio_driving_to_mark(b+1,4,clock_tick));
    {
        struct bots_tick tick={.now=clock_tick,.player=players+1,.object=objects+1,.unit=objects+1};
        assert(radio_movement(b+1,&tick)==2);
        objects[3].object.position=b[1].radio_point;
        assert(radio_movement(b+1,&tick)==1 && b[1].radio_order==RADIO_STOP);
        objects[3].object.position=(real_point3d){0};
    }
    objects[3].unit.driver_object_index=NONE;
    assert(call("jenkins go here",1)==15 && bots_radio_problem(1)==RADIO_WRONG_DRIVER);
    moving_hog=1;
    assert(call("jenkins drive",1)==15 && bots_radio_problem(1)==RADIO_MOVING);
    moving_hog=0;
    objects[1].object.parent_object_index=NONE;
    driver_limit=1;
    assert(call("squad take the wheel",1)==15 && bots_radio_problem(1)==RADIO_DRIVER_LIMIT);
    driver_limit=0;
    objects[1].object.position.x=49;
    assert(call("jenkins drive",1)==15 && bots_radio_problem(1)==RADIO_DISTANCE);
    objects[1].object.position.x=40;
    assert(call("jenkins drive",1)==21);
    objects[0].object.position.x=objects[1].object.position.x=0;
    call("squad as you were",1);
    /* The seat reserved by the first member cannot be picked by the second. */
    objects[127].object.parent_object_index=3;
    objects[3].object.up.k=1;
    objects[3].unit.driver_object_index=NONE;
    assert(call("squad load up",1)==RADIO_LINE_BOARD);
    assert(b[0].radio_seat==2 && b[1].radio_seat==1);
    assert(b[0].radio_vehicle==3 && b[1].radio_vehicle==3);
    objects[0].object.parent_object_index=3;
    assert(call("squad form up",1)==RADIO_LINE_PARTIAL && radio.speaker==2);
    objects[0].object.parent_object_index=objects[127].object.parent_object_index=NONE;
    assert(call("jenkins leave my squad",1)==RADIO_LINE_LEAVE);
    assert(!b[1].squad_member && !b[1].radio_order && b[0].squad_member);
    call("squad disband",1);
    assert(!b[0].squad_member && bots_radio_member(2,2,128));
    call("squad form up",0);
    bots_radio_disband(128);
    for (i=0;i<50;i++) assert(bots_radio_assignment(i,i,127,RADIO_JOIN)==RADIO_LINE_JOIN);
    call("squad form up",1);
    for (i=0;i<127;i++) assert(b[i].radio_order==(i<50?4:0));
    call("squad radio check",1);
    /* Muted, replaced, enemy, dead and respawned midway through a call. */
    muted=1;human=2;players[2].team_index=1;players[3].unit_index=NONE;
    radio.lives[4]=129;
    call("squad hold fire",1);
    assert(radio.speaker==6);
    for (i=0;i<127;i++) assert(!!b[i].quiet_until==(i>=5 && i<50));
    radio.caller_unit=128;
    call("squad engage",0);
    assert(b[5].quiet_until);
    radio.caller_unit=127;
    radio_squad_refresh(b+2,players+2);
    assert(!b[2].squad_member);
    players[127].unit_index=NONE;
    radio_reset(b+3);
    radio_squad_refresh(b+3,players+3);
    assert(b[3].squad_member && !b[3].radio_order);
    players[127].unit_index=127;
    call("squad disband",1);
    for (i=0;i<127;i++) assert(!b[i].squad_member);
    assert(bots_radio_assignment(5,5,127,RADIO_JOIN)==RADIO_LINE_JOIN);
    players[127].quit_out_of_game=1;
    radio_squad_refresh(b+5,players+5);
    assert(!b[5].squad_member);
    return 0;
}
