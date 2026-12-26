package com.voxivoid.recipelab;

import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.nio.charset.Charset;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.zip.CRC32;

/**
 * External 3-stage ISP LUTs loaded from the memory card ({@link #DIR}, DOS 8.3 {@code *.RLT} files) and mirrored into
 * app-internal storage so they survive an in-camera card format.
 *
 * <p>Each {@code .RLT} file is a validated, CRC32-checked binary container ({@link #FILE_SIZE} bytes, little-endian)
 * carrying a 96-knot 10-bit gamma table, a 3x3 Q14 colour matrix, and a 5x9x9 (405-node) signed 7-bit companded YCbCr
 * residual 3D LUT:
 * <ul>
 *   <li><b>Built-in override:</b> when {@code target} names a built-in curve (e.g. {@code fuji-classic-neg}), its gamma,
 *       matrix and 3D LUT transparently override the built-in look without touching the APK or recipes. Removing the file
 *       restores the built-in Public Domain / MIT look.</li>
 *   <li><b>Standalone custom LUT:</b> when {@code target} is {@code lut-01}..{@code lut-16} or empty (auto-assigned),
 *       the LUT occupies a dynamic custom slot in {@link IspProfiles} and appears by its display label in the GAMMA /
 *       COLOR pickers.</li>
 * </ul>
 *
 * <p>Camera-free (no {@code android.*} imports) so {@code tools/test.sh} runs on plain JDK.
 */
public final class ExternalLuts {
    private ExternalLuts() {}

    /** folder at the root of the memory card (8.3 safe, parallel to CustomRecipes.DIR) */
    public static final String DIR = "LUTS";
    /** file extension (8.3 safe) */
    public static final String EXT = ".RLT";
    /** atomic temp file name inside LUTS */
    public static final String TMP = "SAVING.TMP";

    static final int MAGIC_0 = 'R', MAGIC_1 = 'L', MAGIC_2 = 'L', MAGIC_3 = 'T';
    public static final int VERSION = 1;
    public static final int F_GAMMA = 1, F_MATRIX = 2, F_LUT3D = 4;
    static final int HEADER_SIZE = 80;
    static final int GAMMA_BYTES = 96 * 2;
    static final int MATRIX_BYTES = 9 * 4;
    static final int LUT3D_BYTES = IspLut3D.NODES * 3;
    /** exact byte size of an RLLT v1 file: 80 header + 192 gamma + 36 matrix + 1215 lut3d + 1 pad + 4 crc32 = 1528 */
    public static final int FILE_SIZE = HEADER_SIZE + GAMMA_BYTES + MATRIX_BYTES + LUT3D_BYTES + 1 + 4;
    /** number of standalone custom LUT slots (lut-01 .. lut-16) */
    static final int SLOTS = 16;
    static final int LABEL_MAX = 24;

    private static final Charset UTF8 = Charset.forName("UTF-8");

    /** one parsed, validated external LUT */
    public static final class Lut {
        public final String target;       // "" (auto), "lut-01".."lut-16", or a built-in CURVE_CODES entry
        public final String label;        // display label (<= 24 printable ASCII chars)
        public final int flags;
        public final int[] gamma;         // 96 values in 0..1023, monotone non-decreasing
        public final int[] matrixQ14;     // 9 Q14 values, each row sums to 16384
        public final byte[] lut3d;        // 1215 signed bytes in [-64..63], or null when F_LUT3D is unset
        public final String file;         // source filename when loaded from disk (nullable)

        Lut(String target, String label, int flags, int[] gamma, int[] matrixQ14, byte[] lut3d, String file) {
            this.target = target;
            this.label = label;
            this.flags = flags;
            this.gamma = gamma;
            this.matrixQ14 = matrixQ14;
            this.lut3d = lut3d;
            this.file = file;
        }
    }

    /** parse outcome: either a valid {@link Lut} or a human-readable rejection reason */
    public static final class Parsed {
        public final Lut lut;
        public final String error;
        private Parsed(Lut lut, String error) { this.lut = lut; this.error = error; }
        static Parsed ok(Lut l) { return new Parsed(l, null); }
        static Parsed fail(String err) { return new Parsed(null, err); }
    }

    /** outcome of scanning the LUT directory */
    static final class Summary {
        final int overrides, custom;
        final List<String> skipped;
        Summary(int overrides, int custom, List<String> skipped) {
            this.overrides = overrides; this.custom = custom; this.skipped = skipped;
        }
        int total() { return overrides + custom; }
    }

    /** immutable live snapshot swapped atomically on reload */
    private static final class Snapshot {
        final Map<Integer, Lut> byCurve;
        final Map<Integer, Lut> byGamut;
        Snapshot(Map<Integer, Lut> byCurve, Map<Integer, Lut> byGamut) {
            this.byCurve = byCurve; this.byGamut = byGamut;
        }
    }

    private static volatile Snapshot active = new Snapshot(Collections.<Integer, Lut>emptyMap(), Collections.<Integer, Lut>emptyMap());

    // ------------------------------------------------------------ validation & binary codec
    /** A LUT file name the card accepts: 1..8 ASCII letters/digits plus .RLT (any case). */
    public static boolean validFileName(String name) {
        if (name == null || name.length() <= EXT.length() || name.startsWith(".")) return false;
        if (!name.toUpperCase(Locale.US).endsWith(EXT)) return false;
        int n = name.length() - EXT.length();
        if (n < 1 || n > 8) return false;
        for (int i = 0; i < n; i++) {
            char c = name.charAt(i);
            if (!((c >= 'A' && c <= 'Z') || (c >= 'a' && c <= 'z') || (c >= '0' && c <= '9') || c == '_')) return false;
        }
        return true;
    }

    /** Validates untrusted {@code .RLT} bytes (called by LinkServer on PUT); returns null when valid, else an error message. */
    public static String validate(byte[] data) {
        return parse(data, null).error;
    }

    /** Encodes a validated {@link Lut} into the exact {@link #FILE_SIZE}-byte RLLT v1 binary format. */
    public static byte[] encode(String target, String label, int[] gamma, int[] matrixQ14, byte[] lut3d) {
        if (gamma == null || gamma.length != 96) throw new IllegalArgumentException("gamma must have 96 knots");
        if (matrixQ14 == null || matrixQ14.length != 9) throw new IllegalArgumentException("matrix must have 9 ints");
        if (lut3d != null && lut3d.length != LUT3D_BYTES) throw new IllegalArgumentException("lut3d must have 1215 bytes");
        for (int i = 0; i < 96; i++) {
            if (gamma[i] < 0 || gamma[i] > 1023)
                throw new IllegalArgumentException("gamma[" + i + "] out of range 0..1023: " + gamma[i]);
        }
        byte[] out = new byte[FILE_SIZE];
        out[0] = MAGIC_0; out[1] = MAGIC_1; out[2] = MAGIC_2; out[3] = MAGIC_3;
        putInt(out, 4, VERSION);
        putInt(out, 8, F_GAMMA | F_MATRIX | (lut3d != null ? F_LUT3D : 0));
        putFixedString(out, 12, 32, target == null ? "" : target.trim().toLowerCase(Locale.US));
        putFixedString(out, 44, 32, sanitizeLabel(label));
        putInt(out, 76, 0);
        int o = HEADER_SIZE;
        for (int i = 0; i < 96; i++) {
            int v = gamma[i];
            out[o++] = (byte) (v & 0xFF);
            out[o++] = (byte) ((v >> 8) & 0xFF);
        }
        for (int i = 0; i < 9; i++) o = putInt(out, o, matrixQ14[i]);
        if (lut3d != null) System.arraycopy(lut3d, 0, out, o, LUT3D_BYTES);
        CRC32 crc = new CRC32();
        crc.update(out, 0, FILE_SIZE - 4);
        putInt(out, FILE_SIZE - 4, (int) crc.getValue());
        Parsed check = parse(out, null);
        if (check.error != null) throw new IllegalArgumentException("invalid LUT data: " + check.error);
        return out;
    }

    /** Parses and strictly validates an untrusted {@code .RLT} file. */
    public static Parsed parse(byte[] data, String fileName) {
        if (data == null || data.length != FILE_SIZE)
            return Parsed.fail("bad size " + (data == null ? 0 : data.length) + " (expected " + FILE_SIZE + ")");
        if (data[0] != MAGIC_0 || data[1] != MAGIC_1 || data[2] != MAGIC_2 || data[3] != MAGIC_3)
            return Parsed.fail("bad magic");
        int ver = getInt(data, 4);
        if (ver != VERSION) return Parsed.fail("unsupported version " + ver);
        CRC32 crc = new CRC32();
        crc.update(data, 0, FILE_SIZE - 4);
        int wantCrc = getInt(data, FILE_SIZE - 4);
        if ((int) crc.getValue() != wantCrc) return Parsed.fail("crc mismatch");

        int flags = getInt(data, 8);
        if ((flags & (F_GAMMA | F_MATRIX)) != (F_GAMMA | F_MATRIX) || (flags & ~(F_GAMMA | F_MATRIX | F_LUT3D)) != 0)
            return Parsed.fail("bad flags " + flags);

        String target = getFixedString(data, 12, 32).trim().toLowerCase(Locale.US);
        if (target.length() > 0) {
            int c = IspProfiles.indexOf(IspProfiles.CURVE_CODES, target);
            if (c < 1 || IspProfiles.isWithdrawn(c)) return Parsed.fail("unknown target " + target);
        }

        String label = sanitizeLabel(getFixedString(data, 44, 32));
        if (label.length() == 0 && fileName != null) {
            int dot = fileName.lastIndexOf('.');
            label = sanitizeLabel(dot > 0 ? fileName.substring(0, dot) : fileName);
        }

        int[] gamma = new int[96];
        int o = HEADER_SIZE;
        int prev = 0;
        for (int i = 0; i < 96; i++) {
            int v = (data[o++] & 0xFF) | ((data[o++] & 0xFF) << 8);
            if (v < 0 || v > 1023) return Parsed.fail("gamma[" + i + "] out of range: " + v);
            if (i > 0 && v < prev) return Parsed.fail("gamma not monotone at " + i);
            gamma[i] = prev = v;
        }

        int[] matrix = new int[9];
        for (int i = 0; i < 9; i++) {
            int v = getInt(data, o);
            o += 4;
            if (v < -65536 || v > 65536) return Parsed.fail("matrix[" + i + "] out of range: " + v);
            matrix[i] = v;
        }
        for (int r = 0; r < 3; r++) {
            int sum = matrix[r * 3] + matrix[r * 3 + 1] + matrix[r * 3 + 2];
            if (sum != 16384) return Parsed.fail("matrix row " + r + " sum " + sum + " != 16384");
        }

        byte[] lut3d = null;
        if ((flags & F_LUT3D) != 0) {
            lut3d = new byte[LUT3D_BYTES];
            for (int i = 0; i < LUT3D_BYTES; i++) {
                byte b = data[o + i];
                if (b < -64 || b > 63) return Parsed.fail("lut3d[" + i + "] out of 7-bit range: " + b);
                lut3d[i] = b;
            }
        }
        return Parsed.ok(new Lut(target, label, flags, gamma, matrix, lut3d, fileName));
    }

    // ------------------------------------------------------------ loading & runtime lookup
    /** Clears all loaded external LUTs (restores pure built-in defaults; also used by tests). */
    static void clear() {
        active = new Snapshot(Collections.<Integer, Lut>emptyMap(), Collections.<Integer, Lut>emptyMap());
    }

    /**
     * Loads all valid {@code *.RLT} files from {@code cardDir} (mirroring valid copies to {@code storeDir} when provided),
     * or falls back to {@code storeDir} when the memory card is absent. Atomically swaps the active LUT table.
     */
    static Summary reload(File cardDir, File storeDir) {
        File source = (cardDir != null && cardDir.isDirectory()) ? cardDir : storeDir;
        boolean fromCard = source == cardDir && cardDir != null && cardDir.isDirectory();
        List<String> skipped = new ArrayList<String>();
        Map<Integer, Lut> byCurve = new HashMap<Integer, Lut>();
        Map<Integer, Lut> byGamut = new HashMap<Integer, Lut>();
        List<Lut> autoAssign = new ArrayList<Lut>();
        Set<String> validCardFiles = new HashSet<String>();
        int overrides = 0, custom = 0;

        if (source != null && source.isDirectory()) {
            String[] names = source.list();
            if (names != null) {
                Arrays.sort(names, String.CASE_INSENSITIVE_ORDER);
                for (int i = 0; i < names.length; i++) {
                    String name = names[i];
                    if (name.equalsIgnoreCase(TMP) || !name.toUpperCase(Locale.US).endsWith(EXT)) continue;
                    File f = new File(source, name);
                    if (!f.isFile()) continue;
                    byte[] raw = readFile(f);
                    if (raw == null) { skipped.add(name + ": unreadable"); continue; }
                    Parsed p = parse(raw, name);
                    if (p.error != null) { skipped.add(name + ": " + p.error); continue; }
                    if (fromCard && storeDir != null) {
                        validCardFiles.add(name.toUpperCase(Locale.US));
                        mirrorFile(storeDir, name.toUpperCase(Locale.US), raw);
                    }
                    Lut lut = p.lut;
                    if (lut.target.length() == 0) {
                        autoAssign.add(lut);
                    } else {
                        int c = IspProfiles.indexOf(IspProfiles.CURVE_CODES, lut.target);
                        if (byCurve.containsKey(c)) { skipped.add(name + ": duplicate target " + lut.target); continue; }
                        int g = IspProfiles.defaultGamut(c);
                        byCurve.put(c, lut);
                        if (g > 0) byGamut.put(g, lut);
                        if (IspProfiles.isCustomLut(c)) custom++; else overrides++;
                    }
                }
            }
            if (fromCard && storeDir != null && storeDir.isDirectory()) {
                // Remove stale cached mirrors that were deleted from the SD card
                String[] cached = storeDir.list();
                if (cached != null) {
                    for (int i = 0; i < cached.length; i++) {
                        if (cached[i].toUpperCase(Locale.US).endsWith(EXT) && !validCardFiles.contains(cached[i].toUpperCase(Locale.US)))
                            new File(storeDir, cached[i]).delete();
                    }
                }
            }
        }

        // Auto-assign untargeted LUTs into free custom slots (LUT_01 .. LUT_16)
        int nextSlot = 0;
        for (int i = 0; i < autoAssign.size(); i++) {
            Lut lut = autoAssign.get(i);
            while (nextSlot < SLOTS && byCurve.containsKey(IspProfiles.LUT_01 + nextSlot)) nextSlot++;
            if (nextSlot >= SLOTS) { skipped.add(lut.file + ": all " + SLOTS + " custom LUT slots full"); continue; }
            int c = IspProfiles.LUT_01 + nextSlot;
            int g = IspProfiles.G_LUT_01 + nextSlot;
            byCurve.put(c, lut);
            byGamut.put(g, lut);
            custom++;
            nextSlot++;
        }

        active = new Snapshot(byCurve, byGamut);
        return new Summary(overrides, custom, skipped);
    }

    /** External LUT bound to curve index {@code c} (built-in override or custom slot), or null. */
    static Lut forCurve(int c) { return active.byCurve.get(c); }

    /** External LUT bound to gamut index {@code g} (built-in override or custom slot), or null. */
    static Lut forGamut(int g) { return active.byGamut.get(g); }

    /** Whether a custom LUT slot curve index currently has a loaded {@code .RLT}. */
    static boolean hasCustomCurve(int c) { return IspProfiles.isCustomLut(c) && active.byCurve.containsKey(c); }

    /** Whether a custom LUT slot gamut index currently has a loaded {@code .RLT}. */
    static boolean hasCustomGamut(int g) { return IspProfiles.isCustomGamut(g) && active.byGamut.containsKey(g); }

    /** Total number of active loaded external LUTs (overrides + custom slots). */
    static int loadedCount() { return active.byCurve.size(); }

    /** Human-readable label for a custom LUT curve slot, or null if not loaded / blank. */
    static String customCurveLabel(int c) {
        Lut l = active.byCurve.get(c);
        return l != null && l.label.length() > 0 ? l.label : null;
    }

    /** Human-readable label for a custom LUT gamut slot, or null if not loaded / blank. */
    static String customGamutLabel(int g) {
        Lut l = active.byGamut.get(g);
        return l != null && l.label.length() > 0 ? l.label : null;
    }

    // ------------------------------------------------------------ helpers
    private static String sanitizeLabel(String s) {
        if (s == null) return "";
        StringBuilder sb = new StringBuilder(LABEL_MAX);
        for (int i = 0; i < s.length() && sb.length() < LABEL_MAX; i++) {
            char c = s.charAt(i);
            if (c >= 0x20 && c <= 0x7E) sb.append(c);
        }
        return sb.toString().trim();
    }

    private static int putInt(byte[] b, int o, int v) {
        b[o] = (byte) v; b[o + 1] = (byte) (v >> 8); b[o + 2] = (byte) (v >> 16); b[o + 3] = (byte) (v >> 24);
        return o + 4;
    }

    private static int getInt(byte[] b, int o) {
        return (b[o] & 0xFF) | ((b[o + 1] & 0xFF) << 8) | ((b[o + 2] & 0xFF) << 16) | ((b[o + 3] & 0xFF) << 24);
    }

    private static void putFixedString(byte[] b, int off, int len, String s) {
        byte[] bytes = s.getBytes(UTF8);
        int n = Math.min(bytes.length, len);
        System.arraycopy(bytes, 0, b, off, n);
    }

    private static String getFixedString(byte[] b, int off, int len) {
        int end = off;
        while (end < off + len && b[end] != 0) end++;
        return new String(b, off, end - off, UTF8);
    }

    private static byte[] readFile(File f) {
        long len = f.length();
        if (len <= 0 || len > FILE_SIZE * 2L) return null;
        byte[] buf = new byte[(int) len];
        FileInputStream in = null;
        try {
            in = new FileInputStream(f);
            int off = 0;
            while (off < buf.length) {
                int n = in.read(buf, off, buf.length - off);
                if (n < 0) return null;
                off += n;
            }
            return buf;
        } catch (IOException e) {
            return null;
        } finally {
            if (in != null) try { in.close(); } catch (IOException ignored) {}
        }
    }

    private static void mirrorFile(File storeDir, String name, byte[] raw) {
        try {
            if (!storeDir.isDirectory() && !storeDir.mkdirs()) return;
            File dst = new File(storeDir, name);
            if (dst.isFile() && dst.length() == raw.length) {
                byte[] existing = readFile(dst);
                if (existing != null && Arrays.equals(existing, raw)) return;
            }
            File tmp = new File(storeDir, TMP);
            FileOutputStream out = new FileOutputStream(tmp);
            try { out.write(raw); out.flush(); } finally { out.close(); }
            if (dst.exists()) dst.delete();
            if (!tmp.renameTo(dst)) tmp.delete();
        } catch (IOException ignored) {}
    }
}
