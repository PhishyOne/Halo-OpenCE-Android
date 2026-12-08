package com.halo.decomp;

import java.util.HashSet;

/** Local talk intent only: never persisted with the button layout. */
final class TouchVoice {
    static final int TALK_BIT = 1 << 17;
    private final HashSet<Integer> holds = new HashSet<>();
    private final HashSet<Integer> taps = new HashSet<>();
    private boolean latched;

    void down(int finger, boolean toggle) {
        if (toggle) taps.add(finger);
        else holds.add(finger);
    }

    void cancelTap(int finger) { taps.remove(finger); }

    void up(int finger, boolean tap) {
        holds.remove(finger);
        if (taps.remove(finger) && tap) latched = !latched;
    }

    boolean latched() { return latched; }
    int mask() { return latched || !holds.isEmpty() ? TALK_BIT : 0; }

    void reset() {
        holds.clear();
        taps.clear();
        latched = false;
    }
}
