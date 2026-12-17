package com.halo.decomp;

import java.io.File;
import java.io.IOException;
import java.io.OutputStream;
import java.io.RandomAccessFile;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.regex.Pattern;

/** Small, user-initiated debug report for intermittent co-op/LAN issues.
 * No config.toml, keys, accounts, chats or raw game assets are exported.
 * The file is written only to the Android document destination the player
 * chooses. Players should review the report before sharing it with anyone.
 */
final class HaloDiagnostics {
    private static final int MAX_LOG_TAIL = 160 * 1024;
    private static final int MAX_LOG_EXPORT_BYTES = 10 * 1024;
    private static final int MAX_REPORTED_LINES = 160;
    private static final int MAX_LINE = 250;
    private static final int MAX_FILE_NAMES = 48;
    private static final Pattern RELEVANT = Pattern.compile(
        "(?i)(career:|co-op:|network objects|distributed:|respawn|spectat|"
        + "cache file|game_load\\(\\)|map sharing|network connection|"
        + "network went down|objects:|bots: perf|bots: tick|"
        + "failed to load|host has local player|custom edition|"
        + "resource map|structure bsp|bsp:|bitmap:|texture:|"
        + "shader:|gl error|rasterizer:|"
        + "bots: ground gunner|bots: driver |"
        + "bots: bot [0-9]+ (seeking|entered) vehicle|"
        + "starting precaching of map|precaching map|couldn.t find map|"
        + "no cache file can hold map|map .* names itself|"
        + "checksum failed on persistent storage|"
        + "failed to load.*map|damaged media)");
    private static final Pattern PRIVATE_LINE = Pattern.compile(
        "(?i)(password|authorization|bearer|secret|token|credential|"
        + "hardware.id|session.key|invitation.key)");
    private static final Pattern IP = Pattern.compile(
        "\\b(?:\\d{1,3}\\.){3}\\d{1,3}\\b");
    private static final Pattern EMAIL = Pattern.compile(
        "(?i)\\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\\.[A-Z]{2,}\\b");

    private HaloDiagnostics() { }

    private static File safeRegular(File directory, String name) {
        if (directory == null || !directory.isDirectory())
            return null;
        File file = new File(directory, name);
        return file.isFile() && !Files.isSymbolicLink(file.toPath())
            ? file : null;
    }

    private static List<String> selectLogLines(File file) throws IOException {
        List<String> relevant = new ArrayList<>();
        if (file == null)
            return relevant;
        try (RandomAccessFile input = new RandomAccessFile(file, "r")) {
            long length = input.length();
            long start = Math.max(0, length - MAX_LOG_TAIL);
            input.seek(start);
            byte[] bytes = new byte[(int)(length - start)];
            input.readFully(bytes);
            String text = new String(bytes, StandardCharsets.UTF_8);
            String[] lines = text.split("\\r?\\n", -1);
            int from = start > 0 ? 1 : 0; // skip partial first line
            for (int i = from; i < lines.length; i++) {
                String line = lines[i].trim();
                if (line.isEmpty() || PRIVATE_LINE.matcher(line).find() ||
                    !RELEVANT.matcher(line).find())
                    continue;
                if (line.length() > MAX_LINE)
                    line = line.substring(0, MAX_LINE) + "...";
                relevant.add(EMAIL.matcher(IP.matcher(line)
                    .replaceAll("[IP]")).replaceAll("[email]"));
            }
        }
        if (relevant.size() > MAX_REPORTED_LINES)
            relevant = new ArrayList<>(relevant.subList(
                relevant.size() - MAX_REPORTED_LINES, relevant.size()));
        int bytes=0,start=relevant.size();
        while(start>0) {
            int size=relevant.get(start-1).getBytes(StandardCharsets.UTF_8).length+1;
            if(bytes+size>MAX_LOG_EXPORT_BYTES)break;
            bytes+=size;start--;
        }
        return new ArrayList<>(relevant.subList(start,relevant.size()));
    }

    static void write(File root, OutputStream output) throws IOException {
        if (root == null || !root.isDirectory() || output == null)
            throw new IOException("Halo storage or report destination is unavailable.");
        StringBuilder report = new StringBuilder(40 * 1024);
        report.append("Halo local diagnostic report\n");
        report.append("Generated: ").append(Instant.now().toString()).append('\n');
        report.append("This report was saved at the player's request.\n");
        report.append("Check it for private information before sending it.\n\n");

        File stage = safeRegular(root, "last-map-stage.txt");
        if (stage != null && stage.length() <= 160) {
            try {
                List<String> lines = Files.readAllLines(stage.toPath());
                if (lines.size() == 2 && lines.get(0).matches("[a-zA-Z0-9_ .-]{1,63}") &&
                        lines.get(1).matches("[a-z ]{1,64}"))
                    report.append("Last map: ").append(lines.get(0)).append(" / ").append(lines.get(1)).append("\n");
            } catch (IOException unavailable) { /* other diagnostics are still useful */ }
        }
        for (String directoryName : new String[] {"maps", "custom_maps"}) {
            report.append("## ").append(directoryName).append(" inventory\n");
            File directory = new File(root, directoryName);
            File[] items = directory.isDirectory() &&
                !Files.isSymbolicLink(directory.toPath()) ? directory.listFiles() : null;
            if (items == null) {
                report.append("(missing or unavailable)\n");
                continue;
            }
            int count = 0;
            long bytes = 0;
            for (File item : items)
                if (item.isFile() && !Files.isSymbolicLink(item.toPath()) &&
                    item.getName().toLowerCase(Locale.ROOT).endsWith(".map")) {
                    count++;
                    bytes += item.length();
                }
            report.append(count).append(" .map files, ")
                .append(bytes / 1048576).append(" MiB total\n");
            int listed = 0;
            for (File item : items) {
                if (listed >= MAX_FILE_NAMES)
                    break;
                if (item.isFile() && !Files.isSymbolicLink(item.toPath()) &&
                    item.getName().toLowerCase(Locale.ROOT).endsWith(".map")) {
                    report.append("  ")
                        .append(item.getName().replaceAll("[\\r\\n]", "?"))
                        .append(" (").append(item.length()).append(" bytes)\n");
                    listed++;
                }
            }
            if (listed < count)
                report.append("  ... more maps omitted\n");
        }

        report.append("\n## Original campaign-map guidance\n");
        report.append("Use Tools -> CHECK MY MAPS for all ten campaign missions and ")
            .append("thirteen multiplayer maps. The deep scan is intentionally not ")
            .append("run during this export. It checks compressed cache integrity ")
            .append("separately from saved profile checks.\n");
        report.append("\n## Beach Assault installed resource compatibility\n");
        report.append(CeResourceAudit.beachReport(root)).append('\n');
        report.append("\n## Relevant recent game log lines\n");
        int found = 0;
        for (String name : new String[] {"debug.old.txt", "debug_previous.txt", "debug.txt"}) {
            File log = safeRegular(root, name);
            if (log == null)
                log = safeRegular(new File(root, "logs"), name);
            if (log == null)
                continue;
            List<String> lines = selectLogLines(log);
            report.append("-- ").append(name).append(": ")
                .append(lines.size()).append(" relevant lines --\n");
            for (String line : lines) {
                report.append(line).append('\n');
                found++;
            }
        }
        if (found == 0)
            report.append("(No qualifying log lines were found.)\n");
        /* The host's update server writes a small bounded status snapshot
         * in app storage. Android normally prevents Termux from reading
         * another app's logs, so this user-approved export can tell us
         * whether the listener ever bound to the hotspot. */
        report.append("\n## LAN update server\n");
        File lanStatus = safeRegular(root, "lan-update-status.txt");
        if (lanStatus != null && lanStatus.length() > 0 &&
            lanStatus.length() <= 2048) {
            // Files.readString is absent from the Android SDK's java.nio
            // API surface; readAllBytes is supported and bounded by 2 KiB.
            String state = new String(Files.readAllBytes(lanStatus.toPath()),
                StandardCharsets.UTF_8);
            String[] lines = state.split("\\r?\\n");
            for (int i = 0; i < Math.min(lines.length, 8); i++) {
                String line = lines[i].trim();
                if (!line.isEmpty() && !PRIVATE_LINE.matcher(line).find()) {
                    if (line.length() > MAX_LINE)
                        line = line.substring(0, MAX_LINE);
                    report.append(EMAIL.matcher(IP.matcher(line).replaceAll("[IP]"))
                        .replaceAll("[email]")).append('\n');
                }
            }
        } else {
            report.append("(No LAN sharing status; host may never have started a share session.)\n");
        }
        report.append("\n## Recording event history\n");
        report.append(RecordingLog.report(root));
        report.append("\n## Recording file inventory\n");
        File recordings = new File(root, "reels");
        File[] videos = recordings.isDirectory() && !Files.isSymbolicLink(recordings.toPath())
            ? recordings.listFiles(file -> Files.isRegularFile(file.toPath(), java.nio.file.LinkOption.NOFOLLOW_LINKS)
                && file.getName().matches("(?:session-[0-9]{13}\\.mp4(?:\\.pending)?|(?:reel|ending)-[0-9a-f]{32}\\.mp4)"))
            : null;
        if (videos == null || videos.length == 0) report.append("(No completed or pending recordings.)\n");
        else {
            java.util.Arrays.sort(videos, (a, b) -> Long.compare(b.lastModified(), a.lastModified()));
            for (int i = 0; i < Math.min(videos.length, MAX_FILE_NAMES); i++)
                report.append(videos[i].getName()).append(" (").append(videos[i].length()).append(" bytes)\n");
            if (videos.length > MAX_FILE_NAMES) report.append("... more recordings omitted\n");
        }
        report.append("\nNo config.toml, credentials, or map contents included.\n");
        byte[] bytes = report.toString().getBytes(StandardCharsets.UTF_8);
        if (bytes.length > 128 * 1024)
            throw new IOException("Diagnostic report exceeds safe output limit.");
        output.write(bytes);
        output.flush();
    }
}
