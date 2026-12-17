/* Local Android recognizer result. Never sent between machines. */
#ifndef HALO_RADIO_CODES_H
#define HALO_RADIO_CODES_H
enum {
    RADIO_STRIDE=64, RADIO_GROUP_SLOT=127,
    RADIO_JOIN=32, RADIO_LEAVE, RADIO_MEMBER, RADIO_SPREAD, RADIO_DEFEND, RADIO_DISBAND,
    RADIO_LINE_JOIN=43, RADIO_LINE_LEAVE, RADIO_LINE_OUT, RADIO_LINE_FORM,
    RADIO_LINE_SPREAD, RADIO_LINE_DEFEND, RADIO_LINE_BOARD, RADIO_LINE_DISBAND,
    RADIO_LINE_PARTIAL, RADIO_LINE_CHECK, RADIO_LINE_COUNT
};

static inline int radio_group_command(int request)
{
    /* Driver, gunner, passenger and flip requests need one named bot. */
    return request==1 || (request>=4 && request<=7) ||
        (request>=11 && request<=25) || (request>=27 && request<=31) ||
        request==RADIO_SPREAD || request==RADIO_DEFEND || request==RADIO_DISBAND;
}
#endif
