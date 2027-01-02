package com.voxivoid.recipelab;

import static org.junit.jupiter.api.Assertions.*;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.Arrays;
import java.util.concurrent.atomic.AtomicBoolean;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

/**
 * Tests {@link ExifLook}: in-place 32-byte IFD0 {@code ImageDescription} ({@code 0x010E}) stamping on Sony JPEGs
 * without changing file size, plus end-to-end DCF batch tagging from {@code RECIPLAB/PROFILES.TXT}.
 */
class ExifLookTest {

    /** 31 spaces + NUL: the exact 32-byte ImageDescription slot Sony ILCE cameras pre-allocate in IFD0 */
    static byte[] sonyBlankSlot(int size) {
        byte[] b = new byte[size];
        Arrays.fill(b, 0, size - 1, (byte) ' ');
        b[size - 1] = 0;
        return b;
    }

    /** builds a minimal Sony-like JPEG header with IFD0 (ImageDescription 0x010E + Model 0x0110) and SOS marker */
    static byte[] sonyJpeg(boolean le, byte[] descSlot) {
        ByteBuffer t = ByteBuffer.allocate(512).order(le ? ByteOrder.LITTLE_ENDIAN : ByteOrder.BIG_ENDIAN);
        t.put(le ? (byte) 'I' : (byte) 'M').put(le ? (byte) 'I' : (byte) 'M').putShort((short) 42).putInt(8);
        int ifd0 = 8;
        int data = ifd0 + 2 + 2 * 12 + 4;
        t.position(ifd0);
        t.putShort((short) 2);
        entry(t, 0x010E, 2, descSlot.length, data);              // ImageDescription (ASCII)
        entry(t, 0x0110, 2, 10, data + descSlot.length);         // Model "ILCE-6000\0"
        t.putInt(0);
        t.position(data);
        t.put(descSlot);
        t.put("ILCE-6000".getBytes(StandardCharsets.US_ASCII)).put((byte) 0);
        byte[] tiff = Arrays.copyOf(t.array(), t.position());

        ByteArrayOutputStream o = new ByteArrayOutputStream();
        o.write(0xFF); o.write(0xD8);                            // SOI
        int len = 2 + 6 + tiff.length;
        o.write(0xFF); o.write(0xE1); o.write(len >> 8); o.write(len & 0xFF);
        o.write('E'); o.write('x'); o.write('i'); o.write('f'); o.write(0); o.write(0);
        o.write(tiff, 0, tiff.length);
        o.write(0xFF); o.write(0xDA); o.write(0); o.write(2);    // SOS
        o.write(0x11); o.write(0x22); o.write(0x33); o.write(0x44);
        return o.toByteArray();
    }

    private static void entry(ByteBuffer t, int tag, int type, int count, int value) {
        t.putShort((short) tag).putShort((short) type).putInt(count).putInt(value);
    }

    @Test void writesInPlaceForBothByteOrdersWithoutChangingSizeOrOtherBytes() {
        for (boolean le : new boolean[] { true, false }) {
            byte[] before = sonyJpeg(le, sonyBlankSlot(32));
            byte[] jpeg = before.clone();

            String res = ExifLook.writeInPlace(jpeg, "Fuji Classic Neg");
            assertEquals("exif-look: wrote RL:Fuji Classic Neg", res);
            assertEquals(before.length, jpeg.length, "file length must never change");
            assertEquals("RL:Fuji Classic Neg", ExifLook.read(jpeg));
            assertEquals("Fuji Classic Neg", ExifLook.parseLook(ExifLook.read(jpeg)));

            // Idempotent on second call
            assertEquals("exif-look: already RL:Fuji Classic Neg", ExifLook.writeInPlace(jpeg, "Fuji Classic Neg"));

            // Every byte outside the 32-byte ImageDescription slot must be bit-identical
            int diffs = 0;
            for (int i = 0; i < before.length; i++) if (before[i] != jpeg[i]) diffs++;
            assertTrue(diffs > 0 && diffs <= 32, "only bytes inside the 32-byte slot may change, got " + diffs);
            assertTrue(new String(jpeg, StandardCharsets.ISO_8859_1).contains("ILCE-6000"), "Model preserved");
        }
    }

    @Test void neverOverwritesNonBlankUserDescriptionOrDifferentTag() {
        byte[] custom = new byte[32];
        byte[] text = "My holiday photo".getBytes(StandardCharsets.US_ASCII);
        System.arraycopy(text, 0, custom, 0, text.length);
        byte[] jpeg = sonyJpeg(true, custom);
        byte[] snapshot = jpeg.clone();

        assertEquals("exif-look: occupied", ExifLook.writeInPlace(jpeg, "Kodak Portra 400"));
        assertArrayEquals(snapshot, jpeg, "existing user ImageDescription must stay untouched");
        assertNull(ExifLook.parseLook(ExifLook.read(jpeg)), "non-RL description is not a Recipe Lab tag");

        // Also once tagged with one look, a second different look refuses to overwrite it
        byte[] blank = sonyJpeg(true, sonyBlankSlot(32));
        assertEquals("exif-look: wrote RL:Fuji Velvia", ExifLook.writeInPlace(blank, "Fuji Velvia"));
        assertEquals("exif-look: occupied", ExifLook.writeInPlace(blank, "Kodak Gold 200"));
        assertEquals("RL:Fuji Velvia", ExifLook.read(blank));
    }

    @Test void formatsAndTruncatesLongNamesWhilePreservingStrengthSuffix() {
        assertEquals("RL:Fuji Classic Neg", ExifLook.tagValue("Fuji Classic Neg", 32));
        assertEquals("RL:Fuji Classic Neg 80%", ExifLook.tagValue("Fuji Classic Neg 80%", 32));

        // 32-byte slot fits at most 31 ASCII chars + NUL
        String longWithStrength = ExifLook.tagValue("Extremely Long Custom Film Look Name 70%", 32);
        assertNotNull(longWithStrength);
        assertTrue(longWithStrength.length() <= 31, longWithStrength);
        assertTrue(longWithStrength.startsWith("RL:"), longWithStrength);
        assertTrue(longWithStrength.endsWith(" 70%"), "strength suffix preserved: " + longWithStrength);

        String longPlain = ExifLook.tagValue("Extremely Long Custom Film Look Name", 32);
        assertNotNull(longPlain);
        assertEquals(31, longPlain.length(), longPlain);
        assertTrue(longPlain.startsWith("RL:"), longPlain);

        assertNull(ExifLook.tagValue("   ", 32));
        assertNull(ExifLook.tagValue("Fuji", 8), "slot below MIN_SLOT refused");
    }

    @Test void damagedOrTruncatedJpegsNeverThrow() {
        byte[] full = sonyJpeg(true, sonyBlankSlot(32));
        for (int n = 0; n < full.length; n++) {
            byte[] cut = Arrays.copyOf(full, n);
            String res = assertDoesNotThrow(() -> ExifLook.writeInPlace(cut, "Fuji Astia"), "cut at " + n);
            assertTrue(res.startsWith("exif-look: "), res);
        }
        assertEquals("exif-look: no EXIF", ExifLook.writeInPlace((byte[]) null, "Fuji Astia"));
        assertEquals("exif-look: no slot", ExifLook.writeInPlace(ExifDatesTest.jpeg(true, ExifDatesTest.NOW, ExifDatesTest.NOW, ExifDatesTest.NOW), "Fuji Astia"));
    }

    @Test void fileWritePreservesTailAndOnlyWritesWhenModified(@TempDir File dir) throws Exception {
        File f = new File(dir, "DSC00001.JPG");
        byte[] head = sonyJpeg(true, sonyBlankSlot(32));
        byte[] tail = new byte[ExifLook.HEAD + 512];
        Arrays.fill(tail, (byte) 0x5A);
        ByteArrayOutputStream o = new ByteArrayOutputStream();
        o.write(head); o.write(tail);
        Files.write(f.toPath(), o.toByteArray());

        assertEquals("exif-look: wrote RL:Kodak Portra 400", ExifLook.writeInPlace(f, "Kodak Portra 400"));
        byte[] after = Files.readAllBytes(f.toPath());
        assertEquals(head.length + tail.length, after.length);
        assertEquals("RL:Kodak Portra 400", ExifLook.read(after));
        assertEquals((byte) 0x5A, after[after.length - 1], "tail untouched");

        // Second pass leaves mtime unchanged
        assertTrue(f.setLastModified(12345000L));
        assertEquals("exif-look: already RL:Kodak Portra 400", ExifLook.writeInPlace(f, "Kodak Portra 400"));
        assertEquals(12345000L, f.lastModified());
    }

    @Test void tagRecentPhotosMatchesDcfRangesSkipsFactoryAndRespectsSinceDcf(@TempDir File card) throws Exception {
        File folder = new File(new File(card, "DCIM"), "100MSDCF");
        assertTrue(folder.mkdirs());
        File preLog = new File(folder, "DSC00005.JPG");
        File shot1 = new File(folder, "DSC00011.JPG");
        File shot2 = new File(folder, "DSC00012.JPG");
        File factoryShot = new File(folder, "DSC00015.JPG");
        File csShot = new File(folder, "DSC00021.JPG");
        for (File f : new File[] { preLog, shot1, shot2, factoryShot, csShot }) {
            Files.write(f.toPath(), sonyJpeg(true, sonyBlankSlot(32)));
        }

        IspProfiles.Look classicNeg80 = new IspProfiles.Look(
                IspProfiles.FUJI_CLASSIC_NEG, IspProfiles.G_FUJI_CLASSIC_NEG,
                0, 0, 0, IspProfiles.KNEE_OFF, 0, 0, 0, 0, 80);
        String log = ProfileLog.HEAD
                + ProfileLog.line("2027-01-02 10:00:00", "100-0010", "none", "none", classicNeg80, "Fuji Classic Neg")
                + ProfileLog.line("2027-01-02 10:05:00", "100-0012", "none", "none", null, null)
                + ProfileLog.line("2027-01-02 10:10:00", "100-0020", "none", "none", null, "Agfa Vista 200");

        int[] newest = new int[2];
        int tagged = ExifLook.tagRecentPhotos(card, log, null, newest, new AtomicBoolean(false));
        assertEquals(3, tagged, "shot1, shot2, csShot should be tagged; preLog and factoryShot untouched");
        assertArrayEquals(new int[] { 100, 21 }, newest);

        assertNull(ExifLook.read(Files.readAllBytes(preLog.toPath())), "pre-log shot untouched");
        assertEquals("RL:Fuji Classic Neg 80%", ExifLook.read(Files.readAllBytes(shot1.toPath())));
        assertEquals("RL:Fuji Classic Neg 80%", ExifLook.read(Files.readAllBytes(shot2.toPath())));
        assertNull(ExifLook.read(Files.readAllBytes(factoryShot.toPath())), "factory shot untouched");
        assertEquals("RL:Agfa Vista 200", ExifLook.read(Files.readAllBytes(csShot.toPath())));

        // Next pass with sinceDcf = 100-0021 does nothing
        int[] newest2 = new int[2];
        assertEquals(0, ExifLook.tagRecentPhotos(card, log, newest, newest2, new AtomicBoolean(false)));
        assertArrayEquals(new int[] { 0, 0 }, newest2);

        // Stop flag halts tagging immediately
        File shot3 = new File(folder, "DSC00022.JPG");
        Files.write(shot3.toPath(), sonyJpeg(true, sonyBlankSlot(32)));
        assertEquals(0, ExifLook.tagRecentPhotos(card, log, newest, newest2, new AtomicBoolean(true)));
        assertNull(ExifLook.read(Files.readAllBytes(shot3.toPath())));
    }

    @Test void stampsARealSonyA6000SampleJpegInMemoryWithoutMovingAnything() throws Exception {
        File sample = new File("docs/samples/01-factory-st.jpg");
        org.junit.jupiter.api.Assumptions.assumeTrue(sample.isFile());
        byte[] raw = Files.readAllBytes(sample.toPath());
        byte[] copy = raw.clone();
        assertNull(ExifLook.read(copy), "fresh Sony JPEG has blank 32-byte ImageDescription");
        assertEquals("exif-look: wrote RL:Fuji Classic Neg 80%", ExifLook.writeInPlace(copy, "Fuji Classic Neg 80%"));
        assertEquals("RL:Fuji Classic Neg 80%", ExifLook.read(copy));
        assertEquals("Fuji Classic Neg 80%", ExifLook.parseLook(ExifLook.read(copy)));
        assertEquals(raw.length, copy.length);
        int diffs = 0;
        for (int i = 0; i < raw.length; i++) if (raw[i] != copy[i]) diffs++;
        assertTrue(diffs > 0 && diffs <= 32, "only bytes inside the 32-byte Sony 0x010E slot changed: " + diffs);
    }
}
