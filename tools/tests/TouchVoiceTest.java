package com.halo.decomp;

/** Multi-finger talk intent and lifecycle cancellation, without Android. */
public final class TouchVoiceTest {
    private static int checks;
    private static void check(boolean yes, String why) {
        checks++;
        if (!yes) throw new AssertionError(why);
    }
    public static void main(String[] args) {
        TouchVoice voice = new TouchVoice();
        check(voice.mask() == 0 && !voice.latched(), "microphone starts muted");
        voice.down(1, false);
        check(voice.mask() == 1 << 17, "PTT uses its dedicated native bit");
        voice.down(2, false); voice.up(1, false);
        check(voice.mask() != 0, "releasing one of two PTT fingers keeps the other");
        voice.up(2, false);
        check(voice.mask() == 0, "release stops PTT");
        voice.down(3, true);
        check(voice.mask() == 0, "toggle acts on a valid release, not finger down");
        voice.up(3, true);
        check(voice.latched() && voice.mask() != 0, "toggle stays on after release");
        voice.up(3, true);
        check(voice.latched(), "duplicate release cannot toggle");
        voice.down(4, false); voice.down(5, true); voice.up(5, true);
        check(!voice.latched() && voice.mask() != 0, "turning latch off preserves held PTT");
        voice.up(4, false);
        check(voice.mask() == 0, "last hold releases after latch off");
        voice.down(6, true); voice.cancelTap(6); voice.up(6, true);
        check(!voice.latched(), "dragging away and back must not toggle");
        voice.down(7, true); voice.up(7, false);
        check(!voice.latched(), "release outside does not toggle");
        voice.down(8, true); voice.up(8, true); voice.down(9, false);
        voice.reset();
        check(voice.mask() == 0 && !voice.latched(), "pause/background/editor cancels all talk");
        voice.up(8, true); voice.up(9, true);
        check(voice.mask() == 0, "late releases after cancellation cannot restart talk");
        voice.down(10, true); voice.reset(); voice.up(10, true);
        check(voice.mask() == 0, "cancelled pending toggle cannot latch");
        System.out.println("Touch voice: " + checks + " checks passed");
    }
}
