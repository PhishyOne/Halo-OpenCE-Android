package com.halo.decomp;

import java.io.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.*;
import java.util.zip.InflaterInputStream;

/** Offline recovery of the player's existing Xbox Wizard, with independent
 * identity from the scenario tag. Never invent a build, layout or checksum. */
final class WizardRecovery {
    private static final String MAP = "wizard.map";
    private static final int HEADER = 2048, LIMIT = 0x02f00000;
    private static final long TAG_BASE = 0x803A6000L;
    private static final String PATH = "levels\\test\\wizard\\wizard";
    private WizardRecovery() {}

    private static long word(byte[] b, int p) {
        return (b[p] & 255L) | (b[p+1] & 255L) << 8 |
            (b[p+2] & 255L) << 16 | (b[p+3] & 255L) << 24;
    }
    private static boolean text(byte[] b, int p, String s) {
        if (p < 0 || p > b.length - s.length()) return false;
        for (int i = 0; i < s.length(); i++) if (b[p+i] != s.charAt(i)) return false;
        return true;
    }
    private static void require(boolean condition, String reason) throws IOException {
        if (!condition) throw new IOException(reason);
    }
    private static boolean regular(File f) {
        return !Files.isSymbolicLink(f.toPath()) && f.isFile();
    }

    private static int offset(long address, int bytes, int length) throws IOException {
        long value = address - TAG_BASE;
        require(value >= 36 && value <= length - bytes, "Invalid Xbox tag address.");
        return (int)value;
    }
    private static void verifyScenario(File candidate, byte[] header) throws IOException {
        // validate() already checked tag bounds and the complete zlib stream.
        int size = (int)word(header, 20);
        int tag = (int)word(header, 16);
        boolean raw = candidate.length() == word(header, 8);
        try (FileInputStream file = new FileInputStream(candidate)) {
            file.getChannel().position(HEADER);
            try (DataInputStream data = new DataInputStream(raw ? file : new InflaterInputStream(file))) {
                int left = tag - HEADER;
                while (left > 0) {
                    int count = data.skipBytes(left);
                    require(count > 0, "Incomplete map body.");
                    left -= count;
                }
                byte[] tags = new byte[size];
                data.readFully(tags);
                int count = (int)word(tags, 12);
                int table = offset(word(tags, 0), count * 32, size);
                long id = word(tags, 4);
                int index = (int)(id & 65535);
                require(index < count, "Invalid scenario index.");
                int scenario = table + 32 * index;
                require(text(tags, scenario, "rncs") && word(tags, scenario+12) == id,
                    "Invalid scenario tag.");
                int name = offset(word(tags, scenario+16), PATH.length()+1, size);
                require(tags[name+PATH.length()] == 0 &&
                    PATH.equalsIgnoreCase(new String(tags, name, PATH.length(), StandardCharsets.US_ASCII)),
                    "The internal scenario is not Wizard.");
                offset(word(tags, scenario+20), 1, size);
                for (int i = 0; i < count; i++) {
                    long base = word(tags, table + i * 32 + 20);
                    require(base == 0 || (base >= TAG_BASE && base < TAG_BASE + 0x1600000),
                        "Invalid tag data pointer.");
                }
            }
        }
    }

    private static int headerStart(byte[] prefix) throws IOException {
        // Permit a small unwanted prefix. Require an actual Xbox header and
        // the original name even if one of its redundant fields is damaged.
        for (int p = 0; p <= prefix.length - HEADER; p++) {
            if (!text(prefix, p + 32, "wizard\0") && !text(prefix, p + 32, "Wizard\0")) continue;
            boolean head = text(prefix, p, "daeh"), foot = text(prefix, p+2044, "toof");
            long version = word(prefix, p+4);
            if (version == 5) return p;
            if (head && foot && (version == 0 || version == 0xffffffffL)) return p;
            if (head && foot && (version == 7 || version == 609))
                throw new IOException("This is a PC map, not an Xbox map.");
        }
        boolean blank = true;
        for (int i=0; i<HEADER; i++) if (prefix[i]!=0) { blank=false; break; }
        if (blank) throw new IOException("The first 2 KB are blank.");
        if (text(prefix,0,"PK\003\004")) throw new IOException("The file is a ZIP archive.");
        throw new IOException("No recognizable Xbox Wizard header.");
    }

    private static String stage(File source, boolean slot, File temp) throws IOException {
        long length = source.length();
        require(length > HEADER && length <= LIMIT + 65536, "File is empty, truncated or oversized.");
        byte[] header;
        int start;
        try (RandomAccessFile input = new RandomAccessFile(source, "r")) {
            byte[] prefix = new byte[(int)Math.min(length, 65536 + HEADER)];
            input.readFully(prefix);
            start = headerStart(prefix);
            header = Arrays.copyOfRange(prefix, start, start + HEADER);
            long decoded = word(header, 8);
            require(decoded > HEADER && decoded < LIMIT, "Invalid declared map length.");
            long bytes = (slot ? decoded : length - start) - HEADER;
            require(bytes > 0 && bytes <= length-start-HEADER && bytes <= decoded-HEADER,
                "Incomplete or inconsistent map length.");
            // Never change a source file. Only the two constants and a blank
            // version field can be repaired on this temporary copy.
            System.arraycopy("daeh".getBytes(StandardCharsets.US_ASCII),0,header,0,4);
            System.arraycopy("toof".getBytes(StandardCharsets.US_ASCII),0,header,2044,4);
            header[4] = 5;
            header[5] = header[6] = header[7] = 0;
            input.seek(start + HEADER);
            try (OutputStream out = new FileOutputStream(temp)) {
                out.write(header);
                byte[] buffer = new byte[65536];
                while (bytes > 0) {
                    int n = (int)Math.min(buffer.length, bytes);
                    input.readFully(buffer, 0, n);
                    out.write(buffer, 0, n);
                    bytes -= n;
                }
            }
        }
        SidewinderRepair.validate(temp, MAP);
        verifyScenario(temp, header);
        return slot ? "local game cache" : source.getName().equals(MAP) ?
            "installed map data" : "local backup";
    }

    static synchronized String recover(File root) throws IOException {
        require(root != null, "Missing game storage.");
        File maps = new File(root,"maps"), save = new File(root,"save"), z = new File(save,"z");
        require(!Files.isSymbolicLink(maps.toPath()) && maps.isDirectory(), "Unavailable maps folder.");
        File target = new File(maps, MAP);
        require(!Files.isSymbolicLink(target.toPath()) && (!target.exists() || target.isFile()),
            "Unsafe Wizard storage.");
        try {
            SidewinderRepair.validate(target, MAP);
            return "Wizard already passes. Nothing changed.";
        } catch (IOException broken) { /* continue */ }
        List<File> candidates = new ArrayList<>();
        for (int i=8; i>=1; i--) candidates.add(new File(maps, MAP+".previous"+(i==1?"":"."+i)));
        candidates.add(new File(maps, MAP+".replaced"));
        candidates.add(target);
        if (!Files.isSymbolicLink(save.toPath()) && !Files.isSymbolicLink(z.toPath())) {
            for (int i=3; i<6; i++) candidates.add(new File(z, "cache00"+i+".map"));
        }
        File temp = Files.createTempFile(maps.toPath(), "wizard-recover-", ".pending").toFile();
        String reason = "No installed Wizard file.";
        try {
            for (File source : candidates) {
                if (!regular(source)) continue;
                String origin;
                try {
                    origin = stage(source, source.getParentFile().equals(z), temp);
                } catch (IOException invalid) {
                    if (source.equals(target)) reason = invalid.getMessage();
                    continue;
                }
                try (InputStream in = new FileInputStream(temp)) {
                    SidewinderRepair.Result result = SidewinderRepair.install(in, root, MAP, true, null);
                    return "Recovered Wizard from " + origin + "." +
                        (result.backedUpOriginal ? " Earlier file backed up." : "");
                }
            }
            throw new IOException("Wizard unchanged. " + reason + " No verified local copy found.");
        } finally { temp.delete(); }
    }
}
