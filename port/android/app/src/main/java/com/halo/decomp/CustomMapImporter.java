package com.halo.decomp;

import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.RandomAccessFile;
import java.nio.charset.StandardCharsets;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;

/**
 * Import Halo Custom Edition caches, resource maps and BMP previews into the app's
 * own custom_maps folder, through Android's document picker.
 *
 * The user's supplied display name is never trusted as a path; it is checked
 * against a small filename grammar. Maps must have a v609 cache header and
 * matching internal scenario name, while bitmaps/sounds/loc must have the
 * resource type and valid item index layout. Files are copied to temporary
 * files and checked before promotion. Network/default callers never overwrite;
 * the explicit local update path retains one previous copy.
 *
 * This is a structural filter, NOT a guarantee that arbitrary community
 * scripts, geometry or tags are safe or playable. The game validates these
 * again at load time. Keep the first test offline.
 */
final class CustomMapImporter {
    private static final int CACHE_HEADER_BYTES = 0x800;
    private static final int RESOURCE_HEADER_BYTES = 0x10;
    private static final int CHUNK = 64 * 1024;
    private static final long MAX_PREVIEW_BYTES = 16L * 1024 * 1024;
    private static final int MAX_RESOURCE_ITEMS = 100000;
    private static final int MAX_NAMES_BYTES = 16 * 1024 * 1024;
    private static final long MAX_FILE_BYTES = 256L * 1024 * 1024;

    static final class Result {
        final String name;
        final long size;
        final String sha256;
        final boolean resource;
        final boolean replaced;

        Result(String name, long size, String sha256, boolean resource) {
            this(name, size, sha256, resource, false);
        }

        Result(String name, long size, String sha256, boolean resource, boolean replaced) {
            this.name = name;
            this.size = size;
            this.sha256 = sha256;
            this.resource = resource;
            this.replaced = replaced;
        }
    }

    private CustomMapImporter() { }

    private static long u32(byte[] data, int offset) {
        return ((long) data[offset] & 0xFFL) |
            (((long) data[offset + 1] & 0xFFL) << 8) |
            (((long) data[offset + 2] & 0xFFL) << 16) |
            (((long) data[offset + 3] & 0xFFL) << 24);
    }

    static boolean isValidName(String name) {
        return name != null && name.length() <= 55 &&
            name.matches("[A-Za-z0-9][A-Za-z0-9_.-]{0,50}\\.map") &&
            !name.contains("..") &&
            !name.equalsIgnoreCase("con.map") &&
            !name.equalsIgnoreCase("nul.map") &&
            !name.equalsIgnoreCase("prn.map") &&
            !name.equalsIgnoreCase("aux.map");
    }

    /** Pictures use the same safe basename as maps; they never replace maps. */
    static boolean isImportName(String name) {
        return isValidName(name) || (name != null && name.endsWith(".bmp") &&
            isValidName(name.substring(0, name.length() - 4) + ".map"));
    }

    private static void validatePreview(File file) throws IOException {
        // Deliberately accept only plain Windows RGB, a bounded subset of
        // the native BMP reader. No compressed pixels or embedded profiles.
        if (file.length() < 54 || file.length() > MAX_PREVIEW_BYTES)
            throw new IOException("Preview BMP has an invalid size.");
        byte[] h = new byte[54];
        try (RandomAccessFile input = new RandomAccessFile(file, "r")) {
            input.readFully(h);
        }
        long offset = u32(h, 10), dib = u32(h, 14);
        int width = (int)u32(h, 18), height = (int)u32(h, 22);
        int bits = (h[28] & 255) | ((h[29] & 255) << 8);
        if (h[0] != 'B' || h[1] != 'M' || dib != 40 ||
            h[26] != 1 || h[27] != 0 || (bits != 24 && bits != 32) ||
            u32(h, 30) != 0 || width < 1 || width > 2048 ||
            height == 0 || height < -2048 || height > 2048 ||
            offset < 54 || offset > file.length() ||
            u32(h, 2) != file.length())
            throw new IOException("Preview must be an uncompressed 24/32-bit BMP, up to 2048 pixels per side.");
        long stride = (((long)width * bits + 31) / 32) * 4;
        if (stride * Math.abs(height) > file.length() - offset)
            throw new IOException("Preview BMP pixels are truncated.");
    }

    private static boolean resource(String name) {
        return name.equals("bitmaps.map") ||
            name.equals("sounds.map") || name.equals("loc.map");
    }

    private static int resourceType(String name) {
        return name.equals("bitmaps.map") ? 1 :
            name.equals("sounds.map") ? 2 : 3;
    }

    private static void validateMap(File file, String name) throws IOException {
        long size = file.length();
        if (size < CACHE_HEADER_BYTES || size > MAX_FILE_BYTES)
            throw new IOException(name + " has an invalid cache length.");
        byte[] header = new byte[CACHE_HEADER_BYTES];
        try (FileInputStream input = new FileInputStream(file)) {
            int offset = 0;
            while (offset < header.length) {
                int n = input.read(header, offset, header.length - offset);
                if (n < 0)
                    throw new IOException("Incomplete map header: " + name);
                offset += n;
            }
        }
        if (header[0] != 'd' || header[1] != 'a' ||
            header[2] != 'e' || header[3] != 'h' ||
            header[0x7FC] != 't' || header[0x7FD] != 'o' ||
            header[0x7FE] != 'o' || header[0x7FF] != 'f' ||
            u32(header, 4) != 609)
            throw new IOException(name + " is not a Halo Custom Edition v609 map.");

        int terminator = 0x20;
        while (terminator < 0x40 && header[terminator] != 0)
            terminator++;
        if (terminator == 0x40)
            throw new IOException(name + " has no terminated internal map name.");
        String scenario = new String(header, 0x20, terminator - 0x20,
            StandardCharsets.US_ASCII);
        if (!scenario.equalsIgnoreCase(name.substring(0, name.length() - 4)))
            throw new IOException(name + " does not match the scenario in its header.");

        long expected = u32(header, 8);
        long tagsOffset = u32(header, 0x10);
        long tagsBytes = u32(header, 0x14);
        // Some Invader-built caches declare zero, using the physical size.
        if (expected != 0 && expected != size)
            throw new IOException(name + " has inconsistent file length.");
        if (tagsOffset < CACHE_HEADER_BYTES || tagsBytes < 0x28 ||
            tagsBytes > 0x1700000L || tagsOffset > size ||
            tagsBytes > size - tagsOffset)
            throw new IOException(name + " has an invalid tag data range.");

        // Files requiring an OpenSauce memory upgrade cannot load in OpenCE.
        // The game will perform more detailed tag validation at map load.
    }

    private static void validateResource(File file, String name) throws IOException {
        long size = file.length();
        if (size < RESOURCE_HEADER_BYTES || size > MAX_FILE_BYTES)
            throw new IOException(name + " has an invalid resource-map length.");
        try (RandomAccessFile input = new RandomAccessFile(file, "r")) {
            byte[] header = new byte[RESOURCE_HEADER_BYTES];
            input.readFully(header);
            long type = u32(header, 0);
            long namesStart = u32(header, 4);
            long indexStart = u32(header, 8);
            long count = u32(header, 12);
            if (type != resourceType(name) || namesStart < RESOURCE_HEADER_BYTES ||
                indexStart < namesStart || indexStart > size ||
                count > MAX_RESOURCE_ITEMS || count > (size - indexStart) / 12 ||
                indexStart - namesStart > MAX_NAMES_BYTES)
                throw new IOException(name + " has invalid resource metadata.");

            int namesBytes = (int) (indexStart - namesStart);
            byte[] names = new byte[namesBytes];
            input.seek(namesStart);
            input.readFully(names);
            input.seek(indexStart);
            byte[] entry = new byte[12];
            for (long i = 0; i < count; i++) {
                input.readFully(entry);
                long nameAt = u32(entry, 0);
                long payloadSize = u32(entry, 4);
                long payloadAt = u32(entry, 8);
                if (nameAt >= namesBytes || payloadAt < RESOURCE_HEADER_BYTES ||
                    payloadAt > namesStart || payloadSize > namesStart - payloadAt)
                    throw new IOException(name + " has invalid resource item " + i);
                boolean terminated = false;
                for (int n = (int)nameAt; n < namesBytes; n++) {
                    if (names[n] == 0) {
                        terminated = true;
                        break;
                    }
                }
                if (!terminated)
                    throw new IOException(name + " has an unterminated resource name.");
            }
        }
    }

    static void validate(File file, String name) throws IOException {
        if (!isValidName(name))
            throw new IOException("Invalid custom map filename.");
        if (Files.isSymbolicLink(file.toPath()) || !file.isFile())
            throw new IOException("Selected custom map is not a regular file.");
        if (resource(name))
            validateResource(file, name);
        else
            validateMap(file, name);
    }

    static void validateImport(File file, String name) throws IOException {
        if (!isImportName(name) || Files.isSymbolicLink(file.toPath()) || !file.isFile())
            throw new IOException("Invalid custom map or preview file.");
        if (name.endsWith(".bmp")) validatePreview(file);
        else validate(file, name);
    }

    static synchronized Result install(InputStream source, File dataRoot, String name)
            throws IOException {
        return install(source, dataRoot, name, false);
    }

    static synchronized Result install(InputStream source, File dataRoot, String name,
            boolean replace) throws IOException {
        if (!isImportName(name) || source == null)
            throw new IOException("Only standalone Halo Custom Edition .map files or matching .bmp previews are allowed.");
        if (dataRoot == null || !dataRoot.isDirectory())
            throw new IOException("Halo's app storage is unavailable.");

        File custom = new File(dataRoot, "custom_maps");
        if (!custom.isDirectory() && !custom.mkdir())
            throw new IOException("Cannot create the custom_maps folder.");
        if (Files.isSymbolicLink(custom.toPath()) || !custom.isDirectory())
            throw new IOException("The custom_maps folder is not safe to use.");

        boolean preview = name.endsWith(".bmp");
        long limit = preview ? MAX_PREVIEW_BYTES : MAX_FILE_BYTES;
        Path target = new File(custom, name).toPath();
        if (!replace && Files.exists(target, java.nio.file.LinkOption.NOFOLLOW_LINKS))
            throw new IOException(name + " is already installed. No files were overwritten.");

        Path temporary = Files.createTempFile(custom.toPath(), "ce-import-", ".pending");
        try {
            MessageDigest sha;
            try {
                sha = MessageDigest.getInstance("SHA-256");
            } catch (NoSuchAlgorithmException e) {
                throw new IOException("SHA-256 is not available.", e);
            }
            long written = 0;
            try (FileOutputStream output = new FileOutputStream(temporary.toFile())) {
                byte[] bytes = new byte[CHUNK];
                int n;
                while ((n = source.read(bytes)) != -1) {
                    if (n == 0)
                        continue;
                    if (written > limit - n)
                        throw new IOException(name + " exceeds the safe import size limit.");
                    output.write(bytes, 0, n);
                    sha.update(bytes, 0, n);
                    written += n;
                }
                output.getFD().sync();
            }
            if (preview) validatePreview(temporary.toFile());
            else validate(temporary.toFile(), name);
            boolean replaced = promote(temporary, target, replace);
            StringBuilder hex = new StringBuilder(64);
            for (byte b : sha.digest())
                hex.append(String.format(java.util.Locale.ROOT, "%02x", b & 0xff));
            return new Result(name, written, hex.toString(), resource(name), replaced);
        } finally {
            Files.deleteIfExists(temporary);
        }
    }

    private static boolean exists(Path file) {
        return Files.exists(file, java.nio.file.LinkOption.NOFOLLOW_LINKS);
    }

    private static void regularOrAbsent(Path file) throws IOException {
        if (exists(file) && (Files.isSymbolicLink(file) ||
                !Files.isRegularFile(file, java.nio.file.LinkOption.NOFOLLOW_LINKS)))
            throw new IOException("Map or backup is not a regular file: " + file.getFileName());
    }

    private static void move(Path from, Path to, boolean replace) throws IOException {
        if (!replace) {
            Files.move(from, to); // Unlike ATOMIC_MOVE, refuses an existing destination.
            return;
        }
        try {
            Files.move(from, to, StandardCopyOption.ATOMIC_MOVE, StandardCopyOption.REPLACE_EXISTING);
        } catch (AtomicMoveNotSupportedException unsupported) {
            Files.move(from, to, StandardCopyOption.REPLACE_EXISTING);
        }
    }

    private static boolean promote(Path temporary, Path target, boolean replace) throws IOException {
        regularOrAbsent(target);
        if (!exists(target)) {
            // Recover an interrupted earlier update before rotating its backup.
            Path previous = target.resolveSibling(target.getFileName() + ".previous");
            if (replace && exists(previous)) {
                regularOrAbsent(previous);
                move(previous, target, false);
            } else {
                move(temporary, target, false);
                return false;
            }
        }
        if (!replace) throw new IOException("Map is already installed. No files were overwritten.");
        Path previous = target.resolveSibling(target.getFileName() + ".previous");
        regularOrAbsent(previous);
        move(target, previous, true);
        try {
            move(temporary, target, false);
        } catch (IOException failed) {
            try {
                if (!exists(target)) move(previous, target, false);
            } catch (IOException rollback) {
                failed.addSuppressed(rollback);
            }
            throw new IOException("Map update failed. The previous copy is retained.", failed);
        }
        return true;
    }
}
