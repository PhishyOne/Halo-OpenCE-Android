package com.halo.decomp;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Comparator;

public final class RecordingSpaceTest {
    private static int passed;
    private static final long MIB = 1024L * 1024;
    private static void check(boolean condition, String message) {
        passed++;
        if (!condition) throw new AssertionError(message);
    }
    public static void main(String[] args) throws Exception {
        // Exact totals from the U656AA report: the old 160 MiB reservation
        // refused to record despite 156 MiB of video allowance remaining.
        long observedUsed = 373197441L, observedFree = 82153140224L;
        RecordingSpace.Allowance space = RecordingSpace.evaluate(observedUsed, observedFree);
        check(space.allowed(), "Phone's reported state must permit recording");
        check(space.maxBytes == 163673471L, "Use the actual remaining recording allowance");
        check(space.maxBytes < ReelSessionIndex.SOURCE_LIMIT, "Regression must exercise a partial allowance");
        check(observedUsed + space.maxBytes == RecordingSpace.MAX_RAW_BYTES, "Honor the original quota");
        check("ready".equals(space.reason), "Do not report phone storage full");

        space = RecordingSpace.evaluate(0, observedFree);
        check(space.maxBytes == ReelSessionIndex.SOURCE_LIMIT, "Ordinary recording retains its per-file limit");
        space = RecordingSpace.evaluate(0, RecordingSpace.MIN_FREE + 20*MIB);
        check(space.allowed() && space.maxBytes == 20*MIB, "Leave the phone's free-space reserve intact");
        space = RecordingSpace.evaluate(0, RecordingSpace.MIN_FREE);
        check(!space.allowed() && "phone_storage".equals(space.reason), "Identify physical storage pressure");
        check(space.message().contains("Phone storage"), "Explain physical storage pressure");
        space = RecordingSpace.evaluate(RecordingSpace.MAX_RAW_BYTES - 4*MIB, observedFree);
        check(!space.allowed() && "recording_quota".equals(space.reason), "Refuse an unusably short capture");
        check(space.message().contains("Halo's video allowance"), "Explain the app quota rather than phone capacity");
        check(!RecordingSpace.evaluate(Long.MAX_VALUE, Long.MAX_VALUE).allowed(), "No overflow can enable recording");
        check(!RecordingSpace.evaluate(-1, observedFree).allowed(), "Reject unknown accounting");

        Path root = Files.createTempDirectory("halo-recording-space-");
        try {
            Path originals = Files.createDirectory(root.resolve("reels"));
            Path complete = originals.resolve("session-1795990000000.mp4");
            Path pending = originals.resolve("session-1795990000001.mp4.pending");
            Files.write(complete, new byte[17]);
            Files.write(pending, new byte[23]);
            Files.write(originals.resolve("reel-00000000000000000000000000000000.mp4"), new byte[101]);
            Files.write(originals.resolve("unrelated.bin"), new byte[103]);
            Path external = root.resolve("outside.mp4"); Files.write(external, new byte[107]);
            Files.createSymbolicLink(originals.resolve("session-1795990000002.mp4"), external);
            space = RecordingSpace.inspect(originals.toFile(), observedFree);
            check(space.usedBytes == 40, "Count complete and pending originals only, without following symlinks");
            check(Files.size(complete) == 17 && Files.size(pending) == 23, "Accounting must never delete recordings");
            Path linked = root.resolve("linked"); Files.createSymbolicLink(linked, originals);
            check(!RecordingSpace.inspect(linked.toFile(), observedFree).allowed(), "Refuse a linked recording directory");
            check(!RecordingSpace.inspect(root.resolve("missing").toFile(), observedFree).allowed(), "Refuse an unavailable directory");
        } finally {
            try (var files = Files.walk(root)) {
                files.sorted(Comparator.reverseOrder()).forEach(p -> {
                    try { Files.delete(p); } catch (Exception e) { throw new RuntimeException(e); }
                });
            }
        }
        System.out.println("RecordingSpaceTest PASS (" + passed + " checks)");
    }
}
