package com.halo.decomp;

import java.io.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.*;

/** Retire the obsolete Royale prototypes once, retaining their bytes outside
 * custom_maps so neither launcher nor native enumeration can select them. */
final class LegacyRoyaleCleanup {
    static final String RECEIPT = "legacy-royale-retired-v114.txt";
    private LegacyRoyaleCleanup() { }

    static boolean legacyName(String name) {
        return name != null && name.toLowerCase(Locale.ROOT).matches(
            "(?:halo_royale|east_millworks(?:_v[1-8])?)(?:_[0-9a-f]{8})?\\.map");
    }

    private static boolean exists(Path path) {
        return Files.exists(path, LinkOption.NOFOLLOW_LINKS);
    }

    private static void directory(Path path) throws IOException {
        if (Files.isSymbolicLink(path) || !Files.isDirectory(path, LinkOption.NOFOLLOW_LINKS))
            throw new IOException("Unsafe map maintenance folder.");
    }

    private static void retire(Path source, Path folder, List<String> moved) throws IOException {
        if (Files.isSymbolicLink(source) || !Files.isRegularFile(source, LinkOption.NOFOLLOW_LINKS))
            throw new IOException("Old Royale entry is not a regular file: " + source.getFileName());
        Path target = folder.resolve(source.getFileName());
        for (int i = 1; exists(target); i++) {
            if (i > 1000) throw new IOException("Too many retained copies of " + source.getFileName());
            target = folder.resolve(source.getFileName() + "." + i);
        }
        Files.move(source, target);
        moved.add(source.getFileName().toString());
    }

    static int runOnce(File root) throws IOException {
        synchronized (CustomMapImporter.class) {
            if (root == null) throw new IOException("Halo storage is unavailable.");
            directory(root.toPath());
            Path receipt = root.toPath().resolve(RECEIPT);
            if (exists(receipt)) {
                if (Files.isSymbolicLink(receipt) || !Files.isRegularFile(receipt, LinkOption.NOFOLLOW_LINKS))
                    throw new IOException("Unsafe map maintenance receipt.");
                return 0;
            }
            Path custom = root.toPath().resolve("custom_maps");
            List<String> moved = new ArrayList<>();
            int maps = 0;
            if (exists(custom)) {
                directory(custom);
                File[] candidates = custom.toFile().listFiles(f -> legacyName(f.getName()));
                if (candidates == null) throw new IOException("Cannot list installed custom maps.");
                Arrays.sort(candidates, Comparator.comparing(File::getName));
                if (candidates.length > 0) {
                    Path retired = root.toPath().resolve("retired_custom_maps");
                    if (!exists(retired)) Files.createDirectory(retired);
                    directory(retired);
                    for (File map : candidates) {
                        retire(map.toPath(), retired, moved);
                        maps++;
                        String name = map.getName();
                        Path preview = custom.resolve(name.substring(0, name.length()-4) + ".bmp");
                        if (exists(preview)) retire(preview, retired, moved);
                    }
                }
            }
            Path pending = Files.createTempFile(root.toPath(), "royale-retirement-", ".pending");
            try {
                String text = "Old Royale maps removed from installed selection. Recoverable copies: retired_custom_maps/\n" +
                    String.join("\n", moved) + "\n";
                try (FileOutputStream out = new FileOutputStream(pending.toFile())) {
                    out.write(text.getBytes(StandardCharsets.UTF_8));
                    out.getFD().sync();
                }
                Files.move(pending, receipt);
            } finally {
                Files.deleteIfExists(pending);
            }
            return maps;
        }
    }
}
