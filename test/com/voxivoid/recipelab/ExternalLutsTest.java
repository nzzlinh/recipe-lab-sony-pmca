package com.voxivoid.recipelab;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import java.io.File;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Arrays;

import static org.junit.jupiter.api.Assertions.*;

class ExternalLutsTest {

    @AfterEach void cleanup() {
        ExternalLuts.clear();
    }

    private static int[] sampleGamma(int offset) {
        int[] g = new int[96];
        for (int i = 0; i < 96; i++) g[i] = Math.min(1023, offset + i * 10);
        return g;
    }

    private static int[] sampleMatrix() {
        return new int[] { 17000, -400, -216, -120, 16600, -96, 80, -300, 16604 };
    }

    private static byte[] sampleLut3d(int seed) {
        byte[] d = new byte[IspLut3D.NODES * 3];
        for (int i = 0; i < d.length; i++) d[i] = (byte) (((i + seed) % 17) - 8);
        return d;
    }

    @Test void encodeParseRoundTrip() {
        int[] g = sampleGamma(25);
        int[] m = sampleMatrix();
        byte[] d = sampleLut3d(3);
        byte[] raw = ExternalLuts.encode("fuji-classic-neg", "Classic Neg Pro", g, m, d);
        assertEquals(ExternalLuts.FILE_SIZE, raw.length);

        ExternalLuts.Parsed p = ExternalLuts.parse(raw, "CLNEG.RLT");
        assertNull(p.error);
        assertNotNull(p.lut);
        assertEquals("fuji-classic-neg", p.lut.target);
        assertEquals("Classic Neg Pro", p.lut.label);
        assertArrayEquals(g, p.lut.gamma);
        assertArrayEquals(m, p.lut.matrixQ14);
        assertArrayEquals(d, p.lut.lut3d);
    }

    @Test void rejectsCorruptOrInvalidFiles() {
        byte[] valid = ExternalLuts.encode("lut-01", "Test", sampleGamma(0), sampleMatrix(), sampleLut3d(1));

        assertNotNull(ExternalLuts.validate(null));
        assertNotNull(ExternalLuts.validate(new byte[10]));

        byte[] badMagic = valid.clone(); badMagic[0] = 'X';
        assertEquals("bad magic", ExternalLuts.validate(badMagic));

        byte[] badCrc = valid.clone(); badCrc[200] ^= 1;
        assertEquals("crc mismatch", ExternalLuts.validate(badCrc));

        // Non-monotone gamma
        int[] nonMono = sampleGamma(10); nonMono[40] = nonMono[39] - 1;
        assertThrows(IllegalArgumentException.class, () -> ExternalLuts.encode("lut-01", "Bad", nonMono, sampleMatrix(), sampleLut3d(0)));

        // Out-of-range gamma that would silently wrap under uint16 truncation
        int[] wrapHi = sampleGamma(0); wrapHi[0] = 65536;
        assertThrows(IllegalArgumentException.class, () -> ExternalLuts.encode("lut-01", "Bad", wrapHi, sampleMatrix(), sampleLut3d(0)));
        int[] wrapLo = sampleGamma(0); wrapLo[0] = -1;
        assertThrows(IllegalArgumentException.class, () -> ExternalLuts.encode("lut-01", "Bad", wrapLo, sampleMatrix(), sampleLut3d(0)));

        // Bad matrix row sum
        int[] badMat = sampleMatrix(); badMat[0] += 5;
        assertThrows(IllegalArgumentException.class, () -> ExternalLuts.encode("lut-01", "Bad", sampleGamma(0), badMat, sampleLut3d(0)));

        // Out of 7-bit range 3D LUT delta
        byte[] badLut = sampleLut3d(0); badLut[10] = 64;
        assertThrows(IllegalArgumentException.class, () -> ExternalLuts.encode("lut-01", "Bad", sampleGamma(0), sampleMatrix(), badLut));
    }

    @Test void builtInOverrideAppliesAndRevertsCleanly(@TempDir Path tmp) throws Exception {
        File card = tmp.resolve("card/LUTS").toFile();
        File store = tmp.resolve("store/LUTS").toFile();
        assertTrue(card.mkdirs());

        IspProfiles.Look cn = new IspProfiles.Look(IspProfiles.FUJI_CLASSIC_NEG, IspProfiles.G_FUJI_CLASSIC_NEG);
        byte[] builtInEncoded = IspProfiles.encode(cn);

        int[] customGamma = sampleGamma(40);
        int[] customMat = sampleMatrix();
        byte[] customLut3d = sampleLut3d(7);
        Files.write(new File(card, "CLNEG.RLT").toPath(),
                ExternalLuts.encode("fuji-classic-neg", "Classic Neg Override", customGamma, customMat, customLut3d));

        ExternalLuts.Summary s = ExternalLuts.reload(card, store);
        assertEquals(1, s.overrides);
        assertEquals(0, s.custom);
        assertTrue(s.skipped.isEmpty());

        byte[] overriddenEncoded = IspProfiles.encode(cn);
        assertEquals(IspProfiles.FILE_SIZE_LUT3D, overriddenEncoded.length);
        assertFalse(Arrays.equals(builtInEncoded, overriddenEncoded));
        assertArrayEquals(customGamma, IspProfiles.gamma(cn));
        assertArrayEquals(customMat, IspProfiles.matrixQ14(cn));
        assertArrayEquals(customLut3d, IspLut3D.deltas(IspProfiles.G_FUJI_CLASSIC_NEG));

        // Internal mirror survives absent card
        ExternalLuts.Summary fromStore = ExternalLuts.reload(null, store);
        assertEquals(1, fromStore.overrides);
        assertArrayEquals(customGamma, IspProfiles.gamma(cn));

        // Deleting from card cleans mirror and restores built-in look
        assertTrue(new File(card, "CLNEG.RLT").delete());
        ExternalLuts.Summary afterDel = ExternalLuts.reload(card, store);
        assertEquals(0, afterDel.total());
        assertArrayEquals(builtInEncoded, IspProfiles.encode(cn));
        assertFalse(new File(store, "CLNEG.RLT").exists());
    }

    @Test void customSlotsAreHiddenWhenEmptyAndVisibleWhenLoaded(@TempDir Path tmp) throws Exception {
        assertTrue(IspProfiles.isHiddenCurve(IspProfiles.LUT_01));
        assertTrue(IspProfiles.isHiddenGamut(IspProfiles.G_LUT_01));

        // Stepping gamma with no LUTs loaded skips LUT_01..LUT_16 and lands on BW_ACROS
        int[] edit = new int[Params.N];
        edit[Params.R_GAMMA] = IspProfiles.CANON_FAITHFUL;
        Params.step(edit, Params.R_GAMMA, +1, Params.Q_RAWJPG);
        assertEquals(IspProfiles.BW_ACROS, edit[Params.R_GAMMA]);

        // Load two custom LUTs (one explicit slot lut-02, one auto-assigned -> lut-01)
        File card = tmp.resolve("LUTS").toFile();
        assertTrue(card.mkdirs());
        Files.write(new File(card, "A_AUTO.RLT").toPath(),
                ExternalLuts.encode("", "Kodak 2383", sampleGamma(15), sampleMatrix(), sampleLut3d(2)));
        Files.write(new File(card, "B_SLOT2.RLT").toPath(),
                ExternalLuts.encode("lut-02", "CineStill 800T", sampleGamma(30), sampleMatrix(), sampleLut3d(5)));

        ExternalLuts.Summary s = ExternalLuts.reload(card, null);
        assertEquals(0, s.overrides);
        assertEquals(2, s.custom);
        assertFalse(IspProfiles.isHiddenCurve(IspProfiles.LUT_01));
        assertFalse(IspProfiles.isHiddenCurve(IspProfiles.LUT_02));
        assertTrue(IspProfiles.isHiddenCurve(IspProfiles.LUT_03));
        assertEquals("Kodak 2383", IspProfiles.curveLabel(IspProfiles.LUT_01));
        assertEquals("CineStill 800T", IspProfiles.curveLabel(IspProfiles.LUT_02));
        assertEquals("Kodak 2383", IspProfiles.gamutLabel(IspProfiles.G_LUT_01));

        // Stepping from CANON_FAITHFUL now lands on LUT_01 -> LUT_02 -> BW_ACROS
        edit[Params.R_GAMMA] = IspProfiles.CANON_FAITHFUL;
        Params.step(edit, Params.R_GAMMA, +1, Params.Q_RAWJPG);
        assertEquals(IspProfiles.LUT_01, edit[Params.R_GAMMA]);
        assertEquals(IspProfiles.G_LUT_01, edit[Params.R_GAMUT]);
        Params.step(edit, Params.R_GAMMA, +1, Params.Q_RAWJPG);
        assertEquals(IspProfiles.LUT_02, edit[Params.R_GAMMA]);
        Params.step(edit, Params.R_GAMMA, +1, Params.Q_RAWJPG);
        assertEquals(IspProfiles.BW_ACROS, edit[Params.R_GAMMA]);

        // Custom recipe round-trip with lut-01
        IspProfiles.Look look = new IspProfiles.Look(IspProfiles.LUT_01, IspProfiles.G_LUT_01);
        byte[] bin = IspProfiles.encode(look);
        assertEquals(IspProfiles.FILE_SIZE_LUT3D, bin.length);
    }

    @Test void fileNameValidationMatchesFat83() {
        assertTrue(ExternalLuts.validFileName("CLNEG.RLT"));
        assertTrue(ExternalLuts.validFileName("kodak_1.rlt"));
        assertFalse(ExternalLuts.validFileName("TOOLONGNAME.RLT"));
        assertFalse(ExternalLuts.validFileName(".RLT"));
        assertFalse(ExternalLuts.validFileName("CLNEG.CUBE"));
        assertFalse(ExternalLuts.validFileName("../A.RLT"));
    }
}
