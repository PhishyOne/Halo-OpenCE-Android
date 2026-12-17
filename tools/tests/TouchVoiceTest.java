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
        check(voice.mask() == 0, "microphone starts muted");
        voice.down(1);
        check(voice.mask() == 1 << 17, "PTT uses its dedicated native bit");
        voice.down(2); voice.up(1);
        check(voice.mask() != 0, "releasing one of two PTT fingers keeps the other");
        voice.up(2);
        check(voice.mask() == 0, "release stops PTT");
        voice.down(3); voice.down(3); voice.up(3);
        check(voice.mask()==0, "one release clears a duplicate down");
        voice.down(4); voice.down(5); voice.reset();
        check(voice.mask()==0, "pause/editor cancels all holds");
        voice.up(4); voice.up(5);
        check(voice.mask()==0, "stale releases never turn on the microphone");
        System.out.println("Touch voice: " + checks + " checks passed");
    }
}
