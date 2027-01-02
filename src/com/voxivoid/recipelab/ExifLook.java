package com.voxivoid.recipelab;

import java.io.File;
import java.io.RandomAccessFile;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.List;
import java.util.concurrent.atomic.AtomicBoolean;

/**
 * Stamps the active Recipe Lab look into a camera JPEG's EXIF IFD0 {@code ImageDescription} ({@code 0x010E})
 * strictly <b>in place</b>, without changing the file's length by a single byte.
 *
 * <p>Sony cameras pre-allocate a fixed 32-byte ASCII field (31 spaces + NUL) in IFD0 {@code ImageDescription}
 * on every captured JPEG. Writing {@code "RL:<look>"} (or {@code "RL:<look> 80%"} when strength &lt; 100%)
 * inside that pre-allocated slot leaves all TIFF offsets, thumbnails, MakerNotes, JPEG entropy data, and
 * Sony's {@code AVF_INFO} playback database completely intact.
 *
 * <p>Safety rules:
 * <ul>
 *   <li>Zero file-size change: only bytes inside an existing IFD0 ASCII {@code 0x010E} slot of at least
 *       {@link #MIN_SLOT} bytes are touched.</li>
 *   <li>Never overwrites non-blank descriptions (including user-written text or an existing {@code RL:} tag).</li>
 *   <li>Only writes back to disk when the header actually changed, keeping mtime untouched otherwise.</li>
 * </ul>
 *
 * <p>No android.* import may appear here (tools/test.sh).
 */
final class ExifLook {
    private ExifLook() {}

    /** prefix written into ImageDescription so companion apps (ChromaLUT, Lightroom, etc.) recognise Recipe Lab tags */
    static final String PREFIX = "RL:";
    /** how far into a JPEG the EXIF header is read and rewritten */
    static final int HEAD = ExifDates.HEAD;
    /** max JPEGs opened for EXIF writes in a single background pass so large cards never stall the camera */
    static final int MAX_PASS = 64;

    private static final int IMAGE_DESCRIPTION = 0x010E, ASCII = 2, MIN_SLOT = 16, MAX_SLOT = 256;

    /**
     * Formats {@code lookLabel} into an ASCII {@code "RL:..."} string fitting inside {@code slotBytes}
     * (leaving at least one byte for the NUL terminator). Preserves a trailing {@code " NN%"} strength suffix
     * if the name must be truncated. Returns null if {@code lookLabel} is blank or {@code slotBytes} is too small.
     */
    static String tagValue(String lookLabel, int slotBytes) {
        if (slotBytes < MIN_SLOT || lookLabel == null) return null;
        String clean = cleanAscii(lookLabel);
        if (clean == null) return null;
        int maxChars = slotBytes - 1;
        String full = PREFIX + clean;
        if (full.length() <= maxChars) return full;

        // Preserve trailing " NN%" strength suffix (e.g. " 80%") when truncating long names
        String suffix = "";
        String base = clean;
        if (clean.length() > 4 && clean.charAt(clean.length() - 1) == '%'
                && clean.charAt(clean.length() - 4) == ' '
                && isDigit(clean.charAt(clean.length() - 3))
                && isDigit(clean.charAt(clean.length() - 2))) {
            suffix = clean.substring(clean.length() - 4);
            base = clean.substring(0, clean.length() - 4).trim();
        }
        int keep = maxChars - PREFIX.length() - suffix.length();
        if (keep <= 0) return full.substring(0, maxChars).trim();
        String trimmed = base.length() > keep ? base.substring(0, keep).trim() : base;
        return PREFIX + trimmed + suffix;
    }

    /**
     * Parses a Recipe Lab look label from an EXIF {@code ImageDescription} value ({@code "RL:Fuji Classic Neg"}
     * &rarr; {@code "Fuji Classic Neg"}), or returns null when the description is empty or not prefixed with {@link #PREFIX}.
     */
    static String parseLook(String imageDescription) {
        if (imageDescription == null) return null;
        String t = imageDescription.trim();
        if (!t.startsWith(PREFIX)) return null;
        String body = t.substring(PREFIX.length()).trim();
        return body.isEmpty() ? null : body;
    }

    /** reads the EXIF IFD0 {@code ImageDescription} string from a JPEG header (trimmed of NULs/spaces), or null */
    static String read(byte[] jpeg) {
        int[] slot = findSlot(jpeg);
        if (slot == null) return null;
        String s = readAscii(jpeg, slot[0], slot[1]);
        return s.isEmpty() ? null : s;
    }

    /**
     * Writes {@code "RL:<lookLabel>"} in place into {@code jpeg}'s IFD0 {@code ImageDescription} slot.
     * Returns a short status string starting with {@code "exif-look: "}:
     * {@code "exif-look: wrote ..."} when modified, {@code "exif-look: already ..."} when already matching,
     * {@code "exif-look: occupied"} when a non-blank value is already present, or why it was skipped.
     */
    static String writeInPlace(byte[] jpeg, String lookLabel) {
        if (jpeg == null) return "exif-look: no EXIF";
        int[] slot = findSlot(jpeg);
        if (slot == null) return "exif-look: no slot";
        int at = slot[0], count = slot[1];
        String want = tagValue(lookLabel, count);
        if (want == null) return "exif-look: empty look";

        String existing = readAscii(jpeg, at, count);
        if (want.equals(existing)) return "exif-look: already " + want;
        if (!isBlank(jpeg, at, count)) return "exif-look: occupied";

        for (int i = 0; i < count; i++) {
            jpeg[at + i] = i < want.length() ? (byte) want.charAt(i) : 0;
        }
        return "exif-look: wrote " + want;
    }

    /** {@link #writeInPlace(byte[], String)} on a file's first {@link #HEAD} bytes, written back only if modified */
    static String writeInPlace(File f, String lookLabel) {
        if (f == null || !f.isFile()) return "exif-look: no file";
        RandomAccessFile io = null;
        try {
            io = new RandomAccessFile(f, "rw");
            long len = io.length();
            if (len < 16) return "exif-look: no EXIF";
            byte[] head = new byte[(int) Math.min(HEAD, len)];
            io.readFully(head);
            String said = writeInPlace(head, lookLabel);
            if (said.startsWith("exif-look: wrote ")) {
                io.seek(0);
                io.write(head);
            }
            return said;
        } catch (Exception e) {
            return "exif-look: " + e;
        } finally {
            if (io != null) try { io.close(); } catch (Exception ignored) {}
        }
    }

    /**
     * Scans JPEGs under {@code <cardRoot>/DCIM} numbered after {@code sinceDcf} (or all when null / after a DCF
     * reset) and stamps each photo whose {@link ProfileLog#lookForPhoto} resolves to a non-null look.
     *
     * <p>Photos before the first log line or under Factory ({@code gamma=off} with no {@code recipe=}) are skipped
     * in memory without opening the JPEG. At most {@link #MAX_PASS} matching JPEGs are opened per pass.
     *
     * @param outNewestSeen optional 2-element array populated with the highest DCF number processed in this pass
     * @param stop          optional cancellation flag checked before each file (e.g. set in {@code onPause})
     * @return number of JPEG files newly stamped on disk
     */
    static int tagRecentPhotos(File cardRoot, String profilesText, int[] sinceDcf, int[] outNewestSeen, AtomicBoolean stop) {
        if (cardRoot == null || profilesText == null || profilesText.isEmpty()) return 0;
        File dcim = new File(cardRoot, "DCIM");
        int[] newestOnCard = Dcf.newest(dcim);
        if (newestOnCard == null) return 0;
        int[] floor = (sinceDcf != null && Dcf.compare(newestOnCard, sinceDcf) < 0) ? null : sinceDcf;

        List<String> paths = Dcf.jpegs(dcim);
        if (paths.isEmpty()) return 0;
        final List<Photo> todo = new ArrayList<Photo>();
        for (String path : paths) {
            int[] dcf = Dcf.numbers(path);
            if (dcf == null) continue;
            if (floor != null && Dcf.compare(dcf, floor) <= 0) continue;
            todo.add(new Photo(path, dcf));
        }
        if (todo.isEmpty()) return 0;
        Collections.sort(todo, new Comparator<Photo>() {
            @Override public int compare(Photo a, Photo b) { return Dcf.compare(a.dcf, b.dcf); }
        });

        int written = 0, touched = 0;
        int[] lastSeen = null;
        for (Photo p : todo) {
            if (stop != null && stop.get()) break;
            String label = ProfileLog.lookForPhoto(profilesText, p.dcf);
            if (label != null) {
                if (touched >= MAX_PASS) break;
                touched++;
                String said = writeInPlace(new File(p.path), label);
                if (said.startsWith("exif-look: wrote ")) written++;
            }
            lastSeen = p.dcf;
        }
        if (lastSeen != null && outNewestSeen != null && outNewestSeen.length >= 2) {
            outNewestSeen[0] = lastSeen[0];
            outNewestSeen[1] = lastSeen[1];
        }
        return written;
    }

    private static final class Photo {
        final String path;
        final int[] dcf;
        Photo(String path, int[] dcf) { this.path = path; this.dcf = dcf; }
    }

    /** locates IFD0 ASCII tag {@code 0x010E} with {@code count} in [{@link #MIN_SLOT}, {@link #MAX_SLOT}], returning {@code {offset, count}} or null */
    private static int[] findSlot(byte[] b) {
        int tiff = ExifDates.tiffStart(b);
        if (tiff < 0 || tiff + 8 > b.length) return null;
        boolean le = b[tiff] == 'I';
        long ifd0Off = u32u(b, tiff + 4, le);
        if (ifd0Off > b.length - tiff - 2) return null;
        int ifd0 = tiff + (int) ifd0Off;
        int n = u16(b, ifd0, le);
        for (int k = 0; k < n; k++) {
            int e = ifd0 + 2 + 12 * k;
            if (e + 12 > b.length) return null;
            if (u16(b, e, le) != IMAGE_DESCRIPTION) continue;
            if (u16(b, e + 2, le) != ASCII) return null;
            long count = u32u(b, e + 4, le);
            if (count < MIN_SLOT || count > MAX_SLOT) return null;
            long valOff = u32u(b, e + 8, le);
            if (valOff > b.length - tiff - count) return null;
            return new int[] { tiff + (int) valOff, (int) count };
        }
        return null;
    }

    private static boolean isBlank(byte[] b, int at, int count) {
        for (int i = 0; i < count; i++) {
            int c = b[at + i] & 0xFF;
            if (c != 0x00 && c != 0x20) return false;
        }
        return true;
    }

    private static String readAscii(byte[] b, int at, int count) {
        int end = 0;
        while (end < count && b[at + end] != 0) end++;
        StringBuilder s = new StringBuilder(end);
        for (int i = 0; i < end; i++) s.append((char) (b[at + i] & 0xFF));
        return s.toString().trim();
    }

    private static String cleanAscii(String in) {
        StringBuilder s = new StringBuilder();
        boolean sp = false;
        for (int i = 0; i < in.length(); i++) {
            char c = in.charAt(i);
            if (c >= 0x21 && c <= 0x7E) {
                if (sp && s.length() > 0) s.append(' ');
                s.append(c);
                sp = false;
            } else {
                sp = true;
            }
        }
        String out = s.toString();
        return out.isEmpty() ? null : out;
    }

    private static boolean isDigit(char c) { return c >= '0' && c <= '9'; }

    private static int u16(byte[] b, int p, boolean le) {
        int x = b[p] & 0xFF, y = b[p + 1] & 0xFF;
        return le ? x | y << 8 : x << 8 | y;
    }

    private static long u32u(byte[] b, int p, boolean le) {
        long lo = u16(b, p, le), hi = u16(b, p + 2, le);
        return le ? (lo | (hi << 16)) : ((lo << 16) | hi);
    }
}
