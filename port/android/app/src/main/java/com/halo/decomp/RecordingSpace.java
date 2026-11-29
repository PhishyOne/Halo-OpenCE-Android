package com.halo.decomp;

import java.io.File;
import java.nio.file.Files;
import java.nio.file.LinkOption;

/** Read-only recording allowance. Keep existing videos and cap the next one
 * to the space actually available instead of reserving a whole maximum clip. */
final class RecordingSpace {
    static final long MIN_FREE = 500L * 1024 * 1024;
    static final long MAX_RAW_BYTES = 512L * 1024 * 1024;
    static final long MIN_CAPTURE_BYTES = 8L * 1024 * 1024;

    static final class Allowance {
        final long usedBytes, freeBytes, maxBytes;
        final String reason;
        Allowance(long used, long free, long limit, String why) {
            usedBytes = used; freeBytes = free; maxBytes = limit; reason = why;
        }
        boolean allowed() { return maxBytes >= MIN_CAPTURE_BYTES; }
        String message() {
            if ("recording_quota".equals(reason))
                return "Halo's video allowance is full. Manage local recordings to make room.";
            if ("phone_storage".equals(reason))
                return "Phone storage is low. Free space before recording another match.";
            return "Recording storage is unavailable. Check Recording Status for details.";
        }
    }

    private RecordingSpace() { }

    static Allowance evaluate(long used, long free) {
        if (used < 0 || free < 0) return new Allowance(used, free, 0, "unavailable");
        long disk = Math.max(0, free - MIN_FREE);
        long quota = Math.max(0, MAX_RAW_BYTES - used);
        long limit = Math.min(ReelSessionIndex.SOURCE_LIMIT, Math.min(disk, quota));
        String reason = limit >= MIN_CAPTURE_BYTES ? "ready" :
            disk < MIN_CAPTURE_BYTES ? "phone_storage" : "recording_quota";
        return new Allowance(used, free, limit, reason);
    }

    static Allowance inspect(File directory, long free) {
        if (directory == null || !Files.isDirectory(directory.toPath(), LinkOption.NOFOLLOW_LINKS))
            return new Allowance(0, free, 0, "unavailable");
        File[] files = directory.listFiles(file -> {
            String name = file.getName();
            return Files.isRegularFile(file.toPath(), LinkOption.NOFOLLOW_LINKS) &&
                (ReelSessionIndex.safeFileName(name) || (name.endsWith(".pending") &&
                    ReelSessionIndex.safeFileName(name.substring(0, name.length() - 8))));
        });
        if (files == null) return new Allowance(0, free, 0, "unavailable");
        long used = 0;
        for (File file : files) {
            long size = file.length();
            used = size > Long.MAX_VALUE - used ? Long.MAX_VALUE : used + size;
        }
        return evaluate(used, free);
    }
}
