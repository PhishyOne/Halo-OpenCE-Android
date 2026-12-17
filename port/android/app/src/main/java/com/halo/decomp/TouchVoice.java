package com.halo.decomp;

import java.util.HashSet;

/** Local talk intent only: never persisted with the button layout. */
final class TouchVoice {
    static final int TALK_BIT = 1 << 17;
    private final HashSet<Integer> holds = new HashSet<>();

    void down(int finger) { holds.add(finger); }
    void up(int finger) { holds.remove(finger); }
    int mask() { return holds.isEmpty() ? 0 : TALK_BIT; }
    void reset() { holds.clear(); }
}
