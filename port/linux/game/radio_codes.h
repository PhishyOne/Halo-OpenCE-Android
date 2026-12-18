/* Local Android recognizer result. Never sent between machines. */
#ifndef HALO_RADIO_CODES_H
#define HALO_RADIO_CODES_H
enum {
    RADIO_UNCLEAR=2, RADIO_STRIDE=64, RADIO_GROUP_SLOT=127,
    RADIO_JOIN=32, RADIO_LEAVE, RADIO_MEMBER, RADIO_SPREAD, RADIO_DEFEND, RADIO_DISBAND,
    RADIO_LINE_JOIN=43, RADIO_LINE_LEAVE, RADIO_LINE_OUT, RADIO_LINE_FORM,
    RADIO_LINE_SPREAD, RADIO_LINE_DEFEND, RADIO_LINE_BOARD, RADIO_LINE_DISBAND,
    RADIO_LINE_PARTIAL, RADIO_LINE_CHECK, RADIO_LINE_COUNT
};

enum {
    RADIO_OTHER_LEADER=1, RADIO_OTHER_ORDER, RADIO_DUTY, RADIO_SEATED,
    RADIO_NO_HOG, RADIO_DISABLED, RADIO_OCCUPIED, RADIO_DISTANCE,
    RADIO_RESERVED, RADIO_DRIVER_LIMIT, RADIO_FLIPPED, RADIO_SEAT_BLOCKED,
    RADIO_NO_MARK, RADIO_NO_ROUTE, RADIO_WRONG_DRIVER, RADIO_MOVING, RADIO_BOARDING
};

static inline int radio_group_command(int request)
{
    /* Driver dispatch stops after the first acceptance. */
    return request==1 || request==10 || (request>=4 && request<=7) ||
        (request>=11 && request<=25) || (request>=27 && request<=31) ||
        request==RADIO_SPREAD || request==RADIO_DEFEND || request==RADIO_DISBAND;
}
#endif
