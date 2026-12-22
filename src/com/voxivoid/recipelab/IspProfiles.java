package com.voxivoid.recipelab;

/**
 * Picture profiles for the A6000: the published log and video curves (gamma) and gamuts (colour matrix) the camera
 * lacks, with Sony's Picture Profile adjustments on them ({@link Look}), written straight into its image processor by
 * the root helper {@code rlisp} (jni/rlisp/rlisp.c). A profile is part of a recipe (its GAMMA chip and the ones after
 * it). RAM only: the camera is stock again after a power cycle, which is why the app applies the stored one again on
 * every start.
 *
 * The idea of writing a gamma curve and colour matrix into the ISP comes from
 * ivica00/bionz-x-research (mods/arri_isp; MIT, (c) 2026 ivica00,
 * https://github.com/ivica00/bionz-x-research). The A6000 values and code are ours.
 *
 * Everything here is camera-free (tools/test.sh): the 96 gamma words, the matrices, the file the helper reads,
 * the root command line and how the helper's log is read back. No android.* import may appear in this class.
 *
 * Curves with a published formula are computed from it (Sony S-Log2, S-Log3; ITU-R BT.709; BT.2100 HLG), as are the
 * gamuts (S-Gamut, S-Gamut3, S-Gamut3.Cine, BT.2020). Sony's Movie, Still, Cine1-4 and ITU709(800%) have no published
 * formula: they are tables read from the A6500's firmware (tools/sony-gamma.py says where and how they are named).
 */
final class IspProfiles {
    private IspProfiles() {}

    // ------------------------------------------------------------ the look: every parameter a profile recipe holds
    /** gamma curves; OFF is no profile at all (the camera's own look). From MOVIE on, a curve is a table (Sony firmware or fitted film simulation). */
    static final int OFF = 0, SLOG2 = 1, SLOG3 = 2, ITU709 = 3, HLG = 4,
            MOVIE = 5, STILL = 6, CINE1 = 7, CINE2 = 8, CINE3 = 9, CINE4 = 10, ITU709_800 = 11,
            FUJI_PROVIA = 12, FUJI_VELVIA = 13, FUJI_ASTIA = 14, FUJI_CLASSIC_CHROME = 15, FUJI_CLASSIC_NEG = 16,
            FUJI_NOSTALGIC_NEG = 17, FUJI_REALA_ACE = 18, FUJI_PRO_NEG_STD = 19, FUJI_PRO_NEG_HI = 20,
            FUJI_ETERNA = 21, FUJI_BLEACH_BYPASS = 22,
            FFILM_PRO_400H = 23, FFILM_FORTIA_50 = 24, FFILM_SUPERIA_400 = 25, FFILM_C200 = 26,
            FFILM_NATURA_1600 = 27, HASSEL_HNCS = 28, LEICA_CONTEMPORARY = 29, LEICA_CLASSIC = 30,
            LEICA_ETERNAL = 31, GR_POSITIVE_FILM = 32, GR_NEGATIVE_FILM = 33, GR_BLEACH_BYPASS = 34,
            GR_RETRO = 35, GR_CROSS_PROCESS = 36,
            KODAK_PORTRA_160 = 37, KODAK_PORTRA_400 = 38, KODAK_PORTRA_800 = 39, KODAK_GOLD_200 = 40,
            KODAK_ULTRAMAX_400 = 41, KODAK_COLORPLUS_200 = 42, KODAK_EKTAR_100 = 43, KODAK_EKTACHROME = 44,
            KODAK_KODACHROME_64 = 45, KODAK_VISION3_500T = 46, KODAK_VISION_200T = 47,
            CANON_STANDARD = 48, CANON_PORTRAIT = 49, CANON_FAITHFUL = 50, CURVES = 51;
    /** number of curves in share-link version 2 (frozen); newer curves encode as version 3 */
    static final int V2_CURVES = 12;
    /** the file's spelling of each curve (frozen) and what the chip shows (canonical names, no language translates them) */
    static final String[] CURVE_CODES = { "off", "s-log2", "s-log3", "itu709", "hlg",
            "movie", "still", "cine1", "cine2", "cine3", "cine4", "itu709-800",
            "fuji-provia", "fuji-velvia", "fuji-astia", "fuji-classic-chrome", "fuji-classic-neg",
            "fuji-nostalgic-neg", "fuji-reala-ace", "fuji-pro-neg-std", "fuji-pro-neg-hi",
            "fuji-eterna", "fuji-bleach-bypass",
            "fuji-pro-400h", "fuji-fortia-50", "fuji-superia-400", "fuji-c200",
            "fuji-natura-1600", "hasselblad-hncs", "leica-contemporary", "leica-classic",
            "leica-eternal", "gr-positive-film", "gr-negative-film", "gr-bleach-bypass",
            "gr-retro", "gr-cross-process",
            "kodak-portra-160", "kodak-portra-400", "kodak-portra-800", "kodak-gold-200",
            "kodak-ultramax-400", "kodak-colorplus-200", "kodak-ektar-100", "kodak-ektachrome-e100",
            "kodak-kodachrome-64", "kodak-vision3-500t", "kodak-vision-200t",
            "canon-standard", "canon-portrait", "canon-faithful" };
    private static final String[] CURVE_LABEL = { null, "S-Log2", "S-Log3", "ITU709", "HLG",
            "Movie", "Still", "Cine1", "Cine2", "Cine3", "Cine4", "ITU709(800%)",
            "Fuji Provia", "Fuji Velvia", "Fuji Astia", "Fuji Classic Chrome", "Fuji Classic Neg",
            "Fuji Nostalgic Neg", "Fuji Reala Ace", "Fuji Pro Neg Std", "Fuji Pro Neg Hi",
            "Fuji Eterna", "Fuji Bleach Bypass",
            "Fuji Pro 400H", "Fuji Fortia 50", "Fuji Superia 400", "Fuji C200",
            "Fuji Natura 1600", "Hasselblad HNCS", "Leica Contemporary", "Leica Classic",
            "Leica Eternal", "GR Positive Film", "GR Negative Film", "GR Bleach Bypass",
            "GR Retro", "GR Cross Process",
            "Kodak Portra 160", "Kodak Portra 400", "Kodak Portra 800", "Kodak Gold 200",
            "Kodak UltraMax 400", "Kodak ColorPlus 200", "Kodak Ektar 100", "Kodak Ektachrome",
            "Kodachrome 64", "Kodak Vision3 500T", "Kodak Vision 200T",
            "Canon Standard", "Canon Portrait", "Canon Faithful" };

    /** colour modes (gamuts): CAMERA keeps the camera's colour (BT.709); from G_FUJI_PROVIA on, fitted 3x3 colour-science matrices */
    static final int CAMERA = 0, SGAMUT3 = 1, SGAMUT3_CINE = 2, BT2020 = 3,
            G_FUJI_PROVIA = 4, G_FUJI_VELVIA = 5, G_FUJI_ASTIA = 6, G_FUJI_CLASSIC_CHROME = 7, G_FUJI_CLASSIC_NEG = 8,
            G_FUJI_NOSTALGIC_NEG = 9, G_FUJI_REALA_ACE = 10, G_FUJI_PRO_NEG_STD = 11, G_FUJI_PRO_NEG_HI = 12,
            G_FUJI_ETERNA = 13, G_FUJI_BLEACH_BYPASS = 14,
            G_FFILM_PRO_400H = 15, G_FFILM_FORTIA_50 = 16, G_FFILM_SUPERIA_400 = 17, G_FFILM_C200 = 18,
            G_FFILM_NATURA_1600 = 19, G_HASSEL_HNCS = 20, G_LEICA_CONTEMPORARY = 21, G_LEICA_CLASSIC = 22,
            G_LEICA_ETERNAL = 23, G_GR_POSITIVE_FILM = 24, G_GR_NEGATIVE_FILM = 25, G_GR_BLEACH_BYPASS = 26,
            G_GR_RETRO = 27, G_GR_CROSS_PROCESS = 28,
            G_KODAK_PORTRA_160 = 29, G_KODAK_PORTRA_400 = 30, G_KODAK_PORTRA_800 = 31, G_KODAK_GOLD_200 = 32,
            G_KODAK_ULTRAMAX_400 = 33, G_KODAK_COLORPLUS_200 = 34, G_KODAK_EKTAR_100 = 35, G_KODAK_EKTACHROME = 36,
            G_KODAK_KODACHROME_64 = 37, G_KODAK_VISION3_500T = 38, G_KODAK_VISION_200T = 39,
            G_CANON_STANDARD = 40, G_CANON_PORTRAIT = 41, G_CANON_FAITHFUL = 42, GAMUTS = 43;
    /** number of colour modes in share-link version 2 (frozen); newer modes encode as version 3 */
    static final int V2_GAMUTS = 4;

    /**
     * The colour mode a curve is paired with: what changing GAMMA sets. Any other can be picked afterwards.
     */
    static int defaultGamut(int curve) {
        if (curve >= FUJI_PROVIA && curve < CURVES) return G_FUJI_PROVIA + (curve - FUJI_PROVIA);
        switch (curve) {
            case SLOG2: return SGAMUT3;
            case SLOG3: return SGAMUT3_CINE;
            case HLG: return BT2020;
            default: return CAMERA;
        }
    }

    /**
     * LogC3 and ARRI Wide Gamut 3 were in test builds and are gone. Cards and preferences can still name them: the saved
     * look keeps its old numbers ({@link #storedCurve}, {@link #storedGamut}), so a saved ITU709 or HLG stays itself,
     * and a LogC3 reads as no profile, an ARRI WG3 as the camera's colour.
     */
    static final String RETIRED_CURVE = "logc3", RETIRED_GAMUT = "awg3";
    static final int STORED_RETIRED_CURVE = 3, STORED_RETIRED_GAMUT = 4;
    /** the number a saved look keeps for a curve */
    static int storedCurve(int curve) { return curve >= STORED_RETIRED_CURVE ? curve + 1 : curve; }
    /** the curve of a saved number; the retired one is {@link #OFF} */
    static int curveFromStored(int n) { return n == STORED_RETIRED_CURVE ? OFF : n > STORED_RETIRED_CURVE ? n - 1 : n; }
    /** the number a saved look keeps for a colour mode (leaves slot 4 retired for ARRI WG3) */
    static int storedGamut(int gamut) { return gamut >= STORED_RETIRED_GAMUT ? gamut + 1 : gamut; }
    /** the colour mode of a saved number; the retired one falls back to {@link #CAMERA} */
    static int gamutFromStored(int n) { return n == STORED_RETIRED_GAMUT ? CAMERA : n > STORED_RETIRED_GAMUT ? n - 1 : n; }
    static final String[] GAMUT_CODES = { "camera", "s-gamut3", "s-gamut3-cine", "bt2020",
            "fuji-provia", "fuji-velvia", "fuji-astia", "fuji-classic-chrome", "fuji-classic-neg",
            "fuji-nostalgic-neg", "fuji-reala-ace", "fuji-pro-neg-std", "fuji-pro-neg-hi",
            "fuji-eterna", "fuji-bleach-bypass",
            "fuji-pro-400h", "fuji-fortia-50", "fuji-superia-400", "fuji-c200",
            "fuji-natura-1600", "hasselblad-hncs", "leica-contemporary", "leica-classic",
            "leica-eternal", "gr-positive-film", "gr-negative-film", "gr-bleach-bypass",
            "gr-retro", "gr-cross-process",
            "kodak-portra-160", "kodak-portra-400", "kodak-portra-800", "kodak-gold-200",
            "kodak-ultramax-400", "kodak-colorplus-200", "kodak-ektar-100", "kodak-ektachrome-e100",
            "kodak-kodachrome-64", "kodak-vision3-500t", "kodak-vision-200t",
            "canon-standard", "canon-portrait", "canon-faithful" };
    private static final String[] GAMUT_LABEL = { "ITU709 Matrix", "S-Gamut3", "S-Gamut3.Cine", "BT.2020",
            "Fuji Provia", "Fuji Velvia", "Fuji Astia", "Fuji Classic Chrome", "Fuji Classic Neg",
            "Fuji Nostalgic Neg", "Fuji Reala Ace", "Fuji Pro Neg Std", "Fuji Pro Neg Hi",
            "Fuji Eterna", "Fuji Bleach Bypass",
            "Fuji Pro 400H", "Fuji Fortia 50", "Fuji Superia 400", "Fuji C200",
            "Fuji Natura 1600", "Hasselblad HNCS", "Leica Contemporary", "Leica Classic",
            "Leica Eternal", "GR Positive Film", "GR Negative Film", "GR Bleach Bypass",
            "GR Retro", "GR Cross Process",
            "Kodak Portra 160", "Kodak Portra 400", "Kodak Portra 800", "Kodak Gold 200",
            "Kodak UltraMax 400", "Kodak ColorPlus 200", "Kodak Ektar 100", "Kodak Ektachrome",
            "Kodachrome 64", "Kodak Vision3 500T", "Kodak Vision 200T",
            "Canon Standard", "Canon Portrait", "Canon Faithful" };

    /** black gamma ranges: the share of the output it reshapes, as Sony's Narrow / Middle / Wide */
    static final int NARROW = 0, MIDDLE = 1, WIDE = 2;
    static final String[] RANGE_CODES = { "narrow", "middle", "wide" };
    static final double[] RANGE_TOP = { 0.15, 0.25, 0.40 };

    /** the knee point's value for "no knee"; otherwise it is the point in percent, 75..105 */
    static final int KNEE_OFF = 74, KNEE_MIN = 75, KNEE_MAX = 105;

    /** each parameter's range, as the chips step it and a file must hold it */
    static final int BLACK_MAX = 15, BGAMMA_MAX = 7, SLOPE_MAX = 5, SAT_MAX = 32, PHASE_MAX = 7, CONTRAST_MAX = 7;

    /**
     * A picture profile: a gamma curve with Sony's Picture Profile adjustments on it (black level, black gamma, knee) and
     * a contrast S-curve, and a colour mode with saturation and colour phase. All of it becomes the ISP's two tables:
     * the 96 gamma words and the 3x3 matrix ({@link #encode}). Immutable; two looks are equal when every value is.
     */
    static final class Look {
        final int curve, gamut, black, blackGamma, range, knee, slope, sat, phase, contrast;
        Look(int curve, int gamut, int black, int blackGamma, int range, int knee, int slope, int sat, int phase, int contrast) {
            this.curve = curve; this.gamut = gamut; this.black = black; this.blackGamma = blackGamma; this.range = range;
            this.knee = knee; this.slope = slope; this.sat = sat; this.phase = phase; this.contrast = contrast;
        }
        /** a curve and a colour mode, every adjustment at its neutral value */
        Look(int curve, int gamut) { this(curve, gamut, 0, 0, MIDDLE, KNEE_OFF, 0, 0, 0, 0); }

        /** null when every value is in range; else the first that is not, as the file names it */
        String problem() {
            if (curve < 1 || curve >= CURVES) return "gamma";
            if (gamut < 0 || gamut >= GAMUTS) return "color-mode";
            if (Math.abs(black) > BLACK_MAX) return "black-level";
            if (Math.abs(blackGamma) > BGAMMA_MAX) return "black-gamma";
            if (range < 0 || range >= RANGE_CODES.length) return "black-gamma-range";
            if (knee != KNEE_OFF && (knee < KNEE_MIN || knee > KNEE_MAX)) return "knee";
            if (Math.abs(slope) > SLOPE_MAX) return "knee-slope";
            if (Math.abs(sat) > SAT_MAX) return "color-saturation";
            if (Math.abs(phase) > PHASE_MAX) return "color-phase";
            if (Math.abs(contrast) > CONTRAST_MAX) return "s-curve";
            return null;
        }

        /** the same look with the values that do nothing set to their defaults: a range with no black gamma, a slope with no knee */
        Look normal() {
            return new Look(curve, gamut, black, blackGamma, blackGamma == 0 ? MIDDLE : range, knee, knee == KNEE_OFF ? 0 : slope, sat, phase, contrast);
        }

        /** the curve and colour mode, as the messages name the look: "S-Log3 / S-Gamut3.Cine" */
        String name() { return curveLabel(curve) + " / " + gamutLabel(gamut); }

        @Override public boolean equals(Object o) {
            if (!(o instanceof Look)) return false;
            Look a = normal(), b = ((Look) o).normal();
            return a.curve == b.curve && a.gamut == b.gamut && a.black == b.black && a.blackGamma == b.blackGamma && a.range == b.range
                    && a.knee == b.knee && a.slope == b.slope && a.sat == b.sat && a.phase == b.phase && a.contrast == b.contrast;
        }
        @Override public int hashCode() { Look n = normal(); return ((((n.curve * 31 + n.gamut) * 31 + n.black) * 31 + n.blackGamma) * 31 + n.knee) * 31 + n.sat * 7 + n.phase * 3 + n.contrast; }
        @Override public String toString() {
            return CURVE_CODES[curve] + "/" + GAMUT_CODES[gamut] + " bl" + black + " bg" + blackGamma + RANGE_CODES[range].charAt(0)
                    + " knee" + (knee == KNEE_OFF ? "-" : knee + "/" + slope) + " sat" + sat + " ph" + phase + " con" + contrast;
        }
    }

    static String curveLabel(int c) { return c == OFF ? Lang.t("value_off") : CURVE_LABEL[c]; }
    static String gamutLabel(int g) { return GAMUT_LABEL[g]; }
    static String rangeLabel(int r) { return Lang.t(r == NARROW ? "isp_range_narrow" : r == WIDE ? "isp_range_wide" : "isp_range_middle"); }
    static String kneeLabel(int k) { return k == KNEE_OFF ? Lang.t("value_off") : k + "%"; }

    /** a code from {@code codes}, back to its index; -1 for anything else */
    static int indexOf(String[] codes, String code) {
        for (int i = 0; i < codes.length; i++) if (codes[i].equals(code)) return i;
        return -1;
    }

    // ------------------------------------------------------------ gamma: 96 knots, 10-bit out
    /** the linear input (11-bit) of each of the 96 gamma knots of the A6000's ISP table */
    static final int[] KNOTS = knots();
    private static int[] knots() {
        int[] k = new int[96]; int n = 0;
        for (int i = 1; i <= 32; i++) k[n++] = 2 * i;
        for (int v = 68; v <= 128; v += 4) k[n++] = v;
        for (int v = 136; v <= 256; v += 8) k[n++] = v;
        for (int v = 272; v <= 512; v += 16) k[n++] = v;
        for (int v = 576; v <= 1024; v += 64) k[n++] = v;
        for (int v = 1152; v <= 1920; v += 128) k[n++] = v;
        k[n++] = 2047;
        if (n != 96) throw new IllegalStateException("knots " + n);
        return k;
    }
    /** the knot 18% grey sits on: scene linear r = 0.18 * knot / GREY_KNOT (as measured on the A6000's stock curve) */
    static final double GREY_KNOT = 76.0;

    /** Sony S-Log2 (reflectance in, 0..1 of the legal range out) */
    static double slog2(double r) {
        double x = r / 0.9;
        return 0.432699 * Math.log10(155.0 * x / 219.0 + 0.037584) + 0.616596 + 0.03;
    }
    /** Sony S-Log3: the 10-bit code value / 1023 */
    static double slog3(double r) {
        if (r >= 0.01125) return (420.0 + Math.log10((r + 0.01) / (0.18 + 0.01)) * 261.5) / 1023.0;
        return (r * (171.2102946929 - 95.0) / 0.01125 + 95.0) / 1023.0;
    }
    /** ITU-R BT.709 OETF; above 1 it goes on rising, for the knee to bend (the table clips at 1023) */
    static double rec709(double r) {
        r = Math.max(0, r);
        return r < 0.018 ? 4.5 * r : 1.099 * Math.pow(r, 0.45) - 0.099;
    }
    /** BT.2100 HLG OETF; above 1 it goes on rising, like {@link #rec709} */
    static double hlg(double e) {
        e = Math.max(0, e);
        double a = 0.17883277, b = 0.28466892, c = 0.55991073;
        return e <= 1.0 / 12 ? Math.sqrt(3 * e) : a * Math.log(12 * e - b) + c;
    }
    /** HLG scene light of a reflectance: BT.2408 puts 100% diffuse white at 75% HLG, so r = 1 maps to E = 0.26496 */
    static final double HLG_WHITE = 0.26496;

    /**
     * Sony's own curves, 10-bit code values at the 96 knots: the A6500 v1.06 firmware's 2048-entry video tables,
     * resampled so the input each puts 18% grey on lands on {@link #GREY_KNOT}, like every curve here. Written by
     * tools/sony-gamma.py from the firmware; do not edit by hand.
     */
    private static final int[] MOVIE_TABLE = {                         // firmware slot 22
        32, 55, 80, 102, 120, 137, 152, 166, 180, 192, 204, 216, 227, 237, 247, 257, 266, 275, 283, 292, 300, 308, 316, 324,
        332, 339, 347, 354, 360, 367, 374, 380, 393, 405, 417, 429, 441, 452, 462, 473, 484, 494, 503, 513, 523, 532, 541, 550,
        567, 584, 601, 617, 633, 648, 663, 677, 691, 705, 718, 732, 745, 757, 770, 783, 805, 826, 842, 856, 869, 882, 892, 902,
        910, 918, 925, 931, 936, 941, 945, 948, 960, 971, 979, 987, 993, 999, 1005, 1010, 1023, 1023, 1023, 1023, 1023, 1023, 1023, 1023 };
    private static final int[] STILL_TABLE = {                         // firmware slot 0
        17, 30, 45, 60, 75, 89, 104, 119, 133, 146, 159, 172, 185, 195, 206, 219, 231, 241, 251, 261, 270, 280, 289, 299,
        311, 321, 331, 340, 349, 359, 368, 379, 395, 411, 429, 446, 460, 473, 484, 496, 508, 520, 530, 541, 551, 561, 571, 581,
        600, 619, 637, 653, 669, 683, 697, 709, 722, 734, 745, 756, 765, 775, 783, 791, 806, 820, 833, 846, 858, 870, 881, 891,
        899, 906, 913, 920, 926, 932, 938, 943, 960, 971, 979, 987, 993, 999, 1005, 1010, 1023, 1023, 1023, 1023, 1023, 1023, 1023, 1023 };
    private static final int[] CINE1_TABLE = {                         // firmware slot 24
        44, 74, 97, 112, 124, 136, 146, 156, 165, 175, 184, 192, 200, 208, 216, 223, 230, 237, 244, 251, 258, 264, 271, 278,
        284, 290, 296, 302, 308, 314, 319, 325, 336, 346, 357, 367, 377, 387, 396, 406, 415, 423, 432, 441, 449, 457, 465, 472,
        487, 501, 515, 529, 542, 554, 566, 578, 589, 599, 609, 620, 629, 639, 648, 656, 673, 688, 703, 716, 729, 741, 753, 763,
        773, 783, 792, 801, 809, 817, 824, 831, 855, 876, 892, 906, 918, 929, 937, 945, 957, 957, 957, 957, 957, 957, 957, 957 };
    private static final int[] CINE2_TABLE = {                         // firmware slot 25
        41, 68, 89, 103, 114, 125, 134, 143, 152, 160, 168, 176, 184, 191, 198, 205, 211, 218, 224, 230, 236, 243, 248, 255,
        260, 266, 271, 277, 282, 288, 293, 298, 308, 318, 327, 337, 346, 355, 363, 372, 380, 389, 396, 404, 412, 419, 426, 433,
        447, 460, 473, 486, 497, 509, 519, 530, 540, 550, 559, 569, 577, 586, 594, 602, 617, 632, 645, 657, 669, 680, 691, 700,
        710, 719, 727, 735, 742, 749, 756, 762, 785, 803, 819, 832, 843, 852, 860, 867, 878, 878, 878, 878, 878, 878, 878, 878 };
    private static final int[] CINE3_TABLE = {                         // firmware slot 26
        39, 63, 83, 101, 117, 132, 145, 158, 171, 183, 195, 205, 216, 226, 237, 247, 256, 266, 275, 284, 292, 301, 310, 318,
        327, 335, 343, 351, 358, 366, 373, 381, 395, 410, 423, 438, 451, 464, 477, 490, 502, 514, 525, 535, 544, 553, 561, 569,
        584, 597, 609, 621, 631, 641, 650, 658, 666, 674, 681, 688, 695, 701, 707, 713, 724, 734, 744, 752, 761, 769, 776, 783,
        790, 797, 803, 809, 815, 820, 826, 831, 850, 866, 881, 895, 907, 919, 929, 939, 957, 958, 958, 958, 958, 958, 958, 958 };
    private static final int[] CINE4_TABLE = {                         // firmware slot 27
        41, 73, 101, 125, 146, 165, 182, 198, 213, 227, 240, 254, 266, 277, 289, 300, 310, 320, 330, 340, 348, 358, 367, 376,
        384, 392, 401, 409, 416, 424, 431, 439, 453, 467, 480, 494, 507, 519, 531, 543, 555, 566, 575, 585, 593, 601, 609, 616,
        629, 641, 651, 662, 671, 680, 688, 695, 702, 709, 715, 722, 728, 733, 738, 744, 753, 762, 771, 778, 786, 793, 799, 806,
        812, 817, 823, 828, 833, 838, 842, 847, 863, 878, 891, 903, 914, 924, 933, 941, 957, 958, 958, 958, 958, 958, 958, 958 };
    private static final int[] ITU709_800_TABLE = {                         // firmware slot 29
        46, 71, 92, 111, 128, 144, 158, 172, 185, 197, 209, 220, 231, 242, 252, 261, 270, 280, 288, 297, 306, 314, 322, 330,
        337, 345, 353, 360, 367, 373, 380, 387, 400, 413, 426, 437, 449, 460, 472, 483, 494, 504, 514, 524, 534, 543, 552, 560,
        577, 592, 606, 619, 632, 644, 655, 665, 676, 685, 694, 702, 710, 717, 725, 732, 744, 756, 766, 775, 784, 792, 800, 806,
        813, 818, 824, 829, 834, 838, 842, 846, 859, 870, 878, 886, 891, 896, 900, 904, 910, 914, 917, 920, 922, 924, 925, 927 };
    /**
     * Fujifilm film-simulation 96-knot tone curves, extracted via monotone PCHIP from abpy/FujifilmCameraProfiles
     * (CC-BY-NC-SA 4.0) and anchored so Provia matches the A6000's STILL curve at 18% grey (knot 76).
     * Generated by tools/fit-fuji-isp.py; do not edit by hand.
     */
    private static final int[] FUJI_PROVIA_TABLE = {
        13, 27, 43, 58, 72, 86, 99, 113, 127, 141, 154, 168, 182, 195, 208, 221, 233, 245, 257, 268, 280, 290, 301, 311,
        321, 331, 341, 350, 359, 368, 376, 385, 400, 416, 431, 446, 460, 473, 485, 496, 507, 519, 530, 540, 550, 559, 569, 579,
        597, 614, 630, 645, 660, 674, 687, 700, 711, 722, 733, 743, 753, 763, 772, 780, 797, 812, 827, 840, 853, 865, 877, 888,
        898, 908, 918, 926, 934, 941, 948, 954, 975, 989, 1000, 1008, 1015, 1023, 1023, 1023, 1023, 1023, 1023, 1023, 1023, 1023, 1023, 1023 };
    private static final int[] FUJI_VELVIA_TABLE = {
        1, 5, 10, 16, 26, 41, 56, 71, 87, 103, 119, 136, 153, 169, 184, 199, 214, 228, 243, 258, 273, 286, 298, 310,
        322, 333, 343, 353, 363, 373, 382, 390, 408, 424, 438, 451, 463, 476, 488, 500, 511, 521, 531, 540, 549, 558, 567, 575,
        591, 606, 620, 633, 646, 658, 670, 681, 692, 702, 712, 722, 732, 741, 751, 761, 779, 798, 816, 834, 851, 867, 882, 897,
        910, 923, 934, 945, 954, 962, 970, 976, 996, 1008, 1015, 1019, 1021, 1023, 1023, 1023, 1023, 1023, 1023, 1023, 1023, 1023, 1023, 1023 };
    private static final int[] FUJI_ASTIA_TABLE = {
        11, 23, 37, 50, 63, 74, 86, 99, 113, 127, 140, 153, 166, 179, 193, 207, 222, 235, 248, 261, 273, 286, 298, 309,
        321, 331, 342, 352, 362, 372, 382, 391, 407, 423, 439, 454, 468, 482, 495, 507, 519, 531, 542, 553, 563, 572, 582, 592,
        608, 624, 638, 652, 665, 677, 688, 699, 710, 720, 729, 738, 747, 756, 764, 772, 787, 801, 814, 827, 840, 851, 863, 874,
        884, 894, 904, 913, 922, 930, 938, 945, 969, 986, 998, 1007, 1014, 1022, 1023, 1023, 1023, 1023, 1023, 1023, 1023, 1023, 1023, 1023 };
    private static final int[] FUJI_CLASSIC_CHROME_TABLE = {
        6, 15, 24, 36, 49, 61, 74, 88, 102, 116, 129, 143, 157, 171, 184, 198, 211, 224, 237, 249, 261, 273, 285, 296,
        307, 317, 327, 337, 347, 356, 365, 375, 393, 410, 427, 444, 460, 473, 485, 501, 516, 528, 539, 551, 562, 574, 584, 595,
        614, 632, 650, 666, 680, 694, 707, 719, 731, 741, 752, 762, 771, 780, 789, 797, 812, 827, 840, 853, 865, 877, 888, 898,
        907, 917, 925, 933, 941, 948, 954, 959, 978, 992, 1002, 1009, 1016, 1023, 1023, 1023, 1023, 1023, 1023, 1023, 1023, 1023, 1023, 1023 };
    private static final int[] FUJI_CLASSIC_NEG_TABLE = {
        20, 30, 38, 47, 59, 71, 84, 96, 109, 122, 134, 146, 157, 169, 180, 191, 203, 214, 225, 236, 247, 257, 268, 279,
        289, 300, 311, 322, 332, 343, 354, 365, 388, 409, 430, 450, 470, 488, 506, 523, 540, 556, 572, 588, 603, 617, 631, 644,
        668, 690, 711, 730, 747, 763, 778, 790, 802, 814, 825, 836, 845, 853, 859, 866, 879, 892, 905, 915, 923, 930, 939, 947,
        954, 961, 966, 971, 975, 980, 984, 987, 995, 1001, 1005, 1008, 1011, 1012, 1012, 1012, 1012, 1012, 1012, 1012, 1012, 1012, 1012, 1012 };
    private static final int[] FUJI_NOSTALGIC_NEG_TABLE = {
        28, 43, 55, 67, 81, 95, 107, 121, 135, 151, 166, 181, 195, 209, 222, 235, 248, 260, 272, 283, 294, 304, 314, 324,
        333, 342, 351, 360, 368, 376, 384, 392, 407, 423, 438, 453, 467, 480, 492, 504, 515, 526, 537, 548, 559, 570, 580, 590,
        609, 627, 644, 660, 675, 690, 703, 715, 727, 738, 749, 758, 768, 776, 785, 793, 808, 823, 838, 851, 863, 875, 884, 893,
        903, 914, 924, 934, 942, 949, 955, 960, 975, 985, 993, 998, 1003, 1008, 1008, 1008, 1008, 1008, 1008, 1008, 1008, 1008, 1008, 1008 };
    private static final int[] FUJI_REALA_ACE_TABLE = {
        12, 28, 47, 65, 84, 102, 119, 134, 148, 162, 175, 188, 200, 212, 224, 236, 248, 258, 268, 278, 288, 297, 306, 315,
        323, 332, 340, 348, 356, 364, 372, 380, 396, 412, 428, 444, 461, 476, 492, 507, 522, 536, 549, 563, 576, 589, 601, 613,
        635, 656, 675, 692, 709, 724, 738, 751, 762, 773, 784, 793, 802, 811, 819, 827, 841, 854, 866, 877, 887, 897, 906, 914,
        922, 929, 936, 942, 948, 954, 959, 964, 981, 995, 1005, 1013, 1019, 1023, 1023, 1023, 1023, 1023, 1023, 1023, 1023, 1023, 1023, 1023 };
    private static final int[] FUJI_PRO_NEG_STD_TABLE = {
        15, 32, 51, 68, 85, 101, 116, 130, 145, 160, 173, 186, 199, 212, 224, 236, 248, 259, 270, 281, 291, 301, 311, 320,
        329, 337, 345, 353, 361, 370, 379, 388, 403, 418, 432, 446, 459, 472, 484, 496, 508, 519, 529, 540, 550, 560, 569, 579,
        597, 614, 630, 646, 660, 674, 687, 699, 711, 722, 733, 743, 753, 762, 772, 780, 796, 812, 827, 840, 853, 866, 877, 888,
        898, 908, 918, 926, 934, 941, 948, 954, 974, 989, 1000, 1008, 1015, 1023, 1023, 1023, 1023, 1023, 1023, 1023, 1023, 1023, 1023, 1023 };
    private static final int[] FUJI_PRO_NEG_HI_TABLE = {
        5, 12, 21, 30, 42, 55, 68, 81, 96, 110, 124, 139, 154, 169, 183, 197, 211, 224, 238, 251, 264, 276, 288, 300,
        312, 323, 334, 344, 354, 364, 373, 383, 401, 418, 432, 446, 460, 472, 483, 495, 507, 517, 527, 538, 547, 557, 566, 575,
        593, 609, 625, 641, 655, 669, 683, 695, 708, 719, 731, 741, 751, 761, 770, 779, 795, 811, 826, 840, 855, 868, 882, 894,
        906, 918, 929, 939, 948, 957, 964, 971, 992, 1005, 1013, 1018, 1021, 1023, 1023, 1023, 1023, 1023, 1023, 1023, 1023, 1023, 1023, 1023 };
    private static final int[] FUJI_ETERNA_TABLE = {
        28, 56, 79, 99, 116, 133, 147, 160, 172, 184, 194, 205, 215, 225, 235, 245, 255, 265, 274, 283, 292, 301, 310, 319,
        327, 335, 343, 351, 359, 368, 377, 385, 401, 416, 430, 444, 458, 471, 483, 495, 507, 519, 531, 541, 552, 561, 571, 580,
        598, 614, 629, 643, 657, 669, 681, 693, 703, 713, 724, 733, 742, 750, 759, 767, 782, 796, 809, 821, 833, 844, 855, 865,
        874, 883, 891, 899, 907, 915, 922, 928, 953, 973, 990, 1003, 1014, 1023, 1023, 1023, 1023, 1023, 1023, 1023, 1023, 1023, 1023, 1023 };
    private static final int[] FUJI_BLEACH_BYPASS_TABLE = {
        28, 39, 50, 61, 71, 80, 90, 99, 109, 119, 129, 139, 149, 159, 168, 178, 187, 196, 205, 216, 227, 239, 250, 262,
        273, 283, 294, 305, 316, 326, 337, 348, 369, 391, 412, 433, 453, 472, 490, 507, 524, 540, 557, 573, 588, 602, 616, 630,
        655, 678, 700, 720, 739, 756, 771, 783, 795, 806, 818, 830, 839, 847, 854, 861, 875, 888, 899, 908, 916, 924, 931, 938,
        945, 952, 957, 963, 968, 972, 977, 980, 990, 995, 1001, 1006, 1007, 1011, 1011, 1011, 1011, 1011, 1011, 1011, 1011, 1011, 1011, 1011 };
    /**
     * Extended film-look 96-knot tone curves (Fuji Film, Hasselblad HNCS, Leica Q3, Ricoh GR), fitted via
     * tools/fit-extended-isp.py against measured HaldCLUTs, Phocus DCP, Q3 43 telemetry and ColorChecker LUTs.
     */
    private static final int[] FFILM_PRO_400H_TABLE = {
        26, 31, 39, 50, 61, 73, 86, 99, 112, 125, 138, 153, 167, 181, 193, 211, 228, 241, 256, 272, 286, 304, 318, 334,
        353, 369, 384, 398, 412, 426, 440, 457, 479, 500, 523, 545, 561, 574, 587, 600, 611, 625, 632, 643, 652, 661, 670, 679,
        696, 710, 723, 736, 748, 760, 769, 778, 790, 795, 803, 812, 821, 827, 832, 838, 850, 859, 868, 876, 886, 897, 903, 910,
        916, 922, 926, 931, 936, 940, 947, 950, 960, 970, 975, 983, 987, 992, 996, 1001, 1010, 1010, 1010, 1010, 1010, 1010, 1010, 1010 };
    private static final int[] FFILM_FORTIA_50_TABLE = {
        24, 29, 34, 41, 50, 60, 74, 89, 101, 115, 127, 141, 159, 170, 183, 199, 214, 226, 237, 249, 260, 270, 283, 295,
        309, 320, 331, 342, 353, 366, 377, 389, 411, 433, 457, 482, 505, 523, 542, 562, 582, 602, 619, 637, 654, 669, 684, 701,
        729, 753, 775, 793, 811, 824, 837, 847, 858, 867, 876, 884, 890, 897, 902, 908, 917, 926, 934, 941, 947, 954, 960, 965,
        969, 972, 975, 978, 982, 984, 987, 990, 996, 1001, 1006, 1007, 1011, 1013, 1016, 1018, 1023, 1023, 1023, 1023, 1023, 1023, 1023, 1023 };
    private static final int[] FFILM_SUPERIA_400_TABLE = {
        37, 39, 43, 50, 58, 68, 76, 87, 97, 109, 120, 133, 146, 156, 168, 184, 199, 211, 226, 244, 259, 278, 295, 313,
        336, 353, 369, 385, 402, 414, 432, 451, 473, 495, 521, 544, 561, 576, 589, 605, 617, 633, 641, 652, 662, 673, 683, 694,
        714, 732, 748, 762, 777, 790, 802, 813, 824, 831, 838, 848, 856, 863, 869, 873, 885, 893, 900, 909, 917, 926, 930, 938,
        941, 947, 949, 953, 955, 959, 963, 967, 972, 978, 980, 984, 987, 990, 992, 994, 1003, 1003, 1003, 1003, 1003, 1003, 1003, 1003 };
    private static final int[] FFILM_C200_TABLE = {
        10, 20, 30, 42, 56, 68, 81, 95, 108, 120, 133, 148, 163, 176, 191, 208, 225, 240, 254, 268, 281, 294, 307, 320,
        337, 351, 363, 375, 387, 399, 412, 425, 447, 467, 489, 513, 532, 547, 562, 576, 590, 603, 614, 624, 634, 644, 653, 660,
        677, 693, 706, 720, 731, 742, 753, 762, 770, 779, 787, 794, 802, 808, 813, 818, 828, 837, 846, 855, 862, 870, 879, 884,
        890, 894, 900, 904, 909, 913, 919, 921, 936, 945, 953, 959, 966, 974, 982, 990, 1017, 1017, 1017, 1017, 1017, 1017, 1017, 1017 };
    private static final int[] FFILM_NATURA_1600_TABLE = {
        63, 87, 106, 120, 133, 144, 157, 168, 179, 187, 197, 205, 216, 223, 232, 240, 250, 258, 265, 273, 280, 290, 297, 307,
        317, 325, 335, 343, 352, 362, 369, 381, 395, 412, 429, 448, 463, 474, 487, 500, 514, 527, 534, 547, 558, 565, 576, 584,
        601, 618, 634, 647, 660, 672, 682, 691, 702, 712, 719, 729, 738, 744, 751, 757, 769, 781, 792, 803, 814, 823, 832, 841,
        848, 855, 861, 867, 873, 880, 884, 889, 908, 920, 929, 938, 948, 957, 968, 978, 1017, 1017, 1017, 1017, 1017, 1017, 1017, 1017 };
    private static final int[] HASSEL_HNCS_TABLE = {
        15, 31, 50, 68, 85, 101, 117, 131, 146, 159, 172, 184, 196, 208, 219, 230, 241, 252, 262, 272, 282, 292, 301, 310,
        319, 328, 337, 346, 354, 363, 371, 379, 394, 409, 423, 437, 451, 463, 476, 488, 500, 511, 522, 533, 543, 553, 564, 573,
        592, 611, 629, 645, 661, 677, 691, 705, 719, 731, 743, 755, 766, 776, 787, 796, 814, 831, 847, 861, 874, 887, 898, 909,
        919, 928, 937, 945, 952, 960, 966, 972, 993, 1008, 1019, 1023, 1023, 1023, 1023, 1023, 1023, 1023, 1023, 1023, 1023, 1023, 1023, 1023 };
    private static final int[] LEICA_CONTEMPORARY_TABLE = {
        27, 42, 59, 77, 96, 113, 132, 151, 169, 186, 202, 219, 236, 249, 262, 278, 293, 306, 318, 331, 342, 354, 365, 377,
        391, 403, 415, 425, 435, 446, 456, 467, 484, 501, 519, 536, 550, 562, 573, 584, 595, 606, 615, 625, 634, 643, 652, 661,
        677, 693, 708, 722, 735, 746, 757, 766, 776, 785, 793, 801, 808, 816, 822, 828, 839, 850, 860, 871, 880, 890, 898, 906,
        913, 918, 924, 929, 934, 939, 944, 948, 961, 969, 975, 981, 986, 991, 995, 999, 1009, 1009, 1009, 1009, 1009, 1009, 1009, 1009 };
    private static final int[] LEICA_CLASSIC_TABLE = {
        22, 33, 47, 61, 77, 91, 108, 125, 142, 159, 175, 192, 208, 221, 235, 251, 267, 280, 293, 307, 319, 332, 344, 358,
        374, 387, 400, 412, 423, 436, 447, 461, 481, 501, 524, 544, 561, 576, 589, 602, 615, 628, 638, 649, 660, 669, 679, 689,
        707, 724, 739, 753, 766, 776, 787, 795, 804, 813, 820, 827, 833, 840, 845, 850, 860, 869, 877, 885, 893, 900, 906, 913,
        917, 922, 926, 930, 934, 938, 941, 945, 956, 963, 968, 973, 977, 981, 985, 989, 997, 997, 997, 997, 997, 997, 997, 997 };
    private static final int[] LEICA_ETERNAL_TABLE = {
        8, 14, 22, 31, 40, 50, 60, 72, 83, 94, 105, 117, 129, 139, 150, 163, 177, 188, 201, 213, 225, 238, 249, 263,
        279, 293, 306, 318, 331, 344, 356, 371, 394, 416, 442, 467, 487, 505, 520, 536, 552, 568, 581, 595, 608, 621, 634, 647,
        670, 693, 714, 731, 748, 762, 775, 786, 798, 809, 819, 828, 835, 844, 850, 857, 869, 880, 890, 900, 908, 917, 925, 932,
        937, 942, 947, 952, 956, 960, 965, 968, 980, 988, 993, 999, 1003, 1007, 1011, 1014, 1023, 1023, 1023, 1023, 1023, 1023, 1023, 1023 };
    private static final int[] GR_POSITIVE_FILM_TABLE = {
        8, 8, 8, 8, 16, 27, 39, 58, 75, 88, 107, 119, 137, 150, 159, 177, 189, 200, 216, 227, 234, 246, 257, 265,
        280, 294, 302, 314, 328, 338, 347, 362, 378, 401, 420, 443, 455, 471, 484, 496, 512, 524, 533, 546, 555, 565, 579, 589,
        614, 636, 658, 673, 694, 706, 722, 734, 745, 758, 766, 777, 788, 796, 803, 812, 827, 841, 855, 864, 876, 887, 895, 904,
        910, 915, 921, 927, 934, 938, 942, 947, 967, 976, 985, 997, 1003, 1005, 1006, 1008, 1011, 1011, 1011, 1011, 1011, 1011, 1011, 1011 };
    private static final int[] GR_NEGATIVE_FILM_TABLE = {
        12, 12, 23, 33, 50, 64, 81, 95, 111, 124, 136, 150, 162, 173, 187, 200, 215, 226, 236, 247, 257, 266, 275, 286,
        297, 307, 320, 329, 338, 351, 362, 373, 392, 409, 431, 448, 463, 475, 487, 500, 511, 524, 534, 544, 556, 568, 577, 589,
        607, 629, 647, 666, 680, 696, 709, 722, 735, 745, 758, 769, 776, 786, 792, 797, 810, 822, 833, 845, 855, 866, 876, 884,
        891, 898, 903, 908, 911, 917, 922, 927, 940, 953, 960, 967, 974, 981, 987, 992, 1003, 1003, 1003, 1003, 1003, 1003, 1003, 1003 };
    private static final int[] GR_BLEACH_BYPASS_TABLE = {
        8, 8, 8, 8, 24, 38, 57, 73, 90, 107, 119, 135, 147, 159, 175, 188, 204, 216, 225, 238, 249, 258, 266, 279,
        290, 299, 316, 326, 335, 349, 360, 370, 390, 405, 429, 444, 464, 476, 489, 505, 515, 530, 540, 548, 562, 574, 582, 595,
        616, 640, 656, 678, 692, 710, 722, 735, 750, 758, 772, 783, 789, 800, 808, 814, 829, 843, 853, 868, 876, 888, 899, 905,
        911, 918, 923, 928, 930, 939, 946, 951, 964, 979, 986, 992, 996, 1000, 1004, 1006, 1011, 1011, 1011, 1011, 1011, 1011, 1011, 1011 };
    private static final int[] GR_RETRO_TABLE = {
        50, 59, 69, 79, 89, 100, 113, 126, 138, 150, 161, 173, 185, 195, 206, 219, 233, 245, 257, 269, 280, 292, 303, 316,
        330, 342, 354, 365, 376, 387, 397, 409, 426, 442, 460, 476, 489, 501, 511, 522, 532, 542, 549, 558, 565, 573, 580, 588,
        602, 616, 630, 642, 655, 666, 676, 684, 692, 700, 707, 714, 720, 726, 732, 738, 749, 760, 770, 780, 790, 800, 810, 819,
        827, 834, 842, 850, 857, 865, 873, 880, 907, 925, 939, 954, 966, 977, 989, 999, 1023, 1023, 1023, 1023, 1023, 1023, 1023, 1023 };
    private static final int[] GR_CROSS_PROCESS_TABLE = {
        49, 57, 65, 74, 83, 93, 104, 114, 124, 134, 143, 152, 161, 169, 178, 188, 199, 208, 217, 227, 236, 247, 256, 267,
        281, 293, 306, 317, 329, 342, 355, 371, 394, 419, 447, 474, 496, 517, 535, 554, 572, 591, 606, 622, 637, 651, 666, 680,
        706, 732, 756, 777, 797, 815, 833, 848, 863, 877, 889, 901, 910, 919, 926, 933, 943, 951, 957, 963, 967, 972, 976, 979,
        981, 984, 986, 988, 989, 991, 993, 994, 1000, 1003, 1006, 1008, 1010, 1013, 1015, 1017, 1023, 1023, 1023, 1023, 1023, 1023, 1023, 1023 };
    /** Kodak 11 color film stocks fitted via tools/fit-kodak-canon-isp.py against Pat David/RawTherapee, t3mujinpack and grmod 3D LUTs. */
    private static final int[] KODAK_PORTRA_160_TABLE = {
        13, 16, 20, 27, 36, 47, 59, 71, 85, 100, 114, 131, 147, 161, 175, 194, 213, 228, 242, 261, 277, 295, 311, 328,
        348, 365, 381, 395, 409, 422, 438, 455, 475, 495, 518, 537, 553, 566, 578, 590, 601, 615, 622, 631, 641, 650, 658, 666,
        684, 697, 713, 724, 737, 749, 759, 770, 779, 786, 794, 804, 812, 820, 827, 832, 845, 855, 864, 875, 886, 897, 904, 913,
        920, 926, 931, 936, 941, 947, 953, 957, 970, 979, 985, 992, 997, 1002, 1007, 1010, 1023, 1023, 1023, 1023, 1023, 1023, 1023, 1023 };
    private static final int[] KODAK_PORTRA_400_TABLE = {
        21, 24, 28, 35, 43, 55, 67, 81, 94, 109, 123, 142, 156, 170, 185, 204, 223, 236, 254, 270, 286, 303, 320, 336,
        358, 375, 391, 406, 422, 436, 452, 470, 492, 515, 542, 562, 579, 594, 609, 621, 633, 647, 655, 666, 678, 686, 695, 705,
        722, 737, 751, 764, 777, 787, 798, 808, 820, 826, 834, 842, 851, 856, 863, 867, 880, 889, 897, 905, 915, 925, 930, 938,
        942, 948, 952, 956, 961, 964, 970, 973, 981, 989, 995, 999, 1003, 1007, 1010, 1013, 1023, 1023, 1023, 1023, 1023, 1023, 1023, 1023 };
    private static final int[] KODAK_PORTRA_800_TABLE = {
        29, 34, 40, 51, 60, 71, 82, 93, 103, 115, 126, 139, 149, 160, 170, 186, 199, 210, 223, 237, 250, 265, 279, 293,
        312, 326, 340, 354, 368, 381, 395, 412, 434, 456, 482, 506, 525, 540, 557, 572, 586, 603, 613, 626, 637, 649, 660, 672,
        693, 712, 731, 746, 762, 775, 788, 799, 813, 820, 828, 838, 846, 854, 861, 867, 879, 889, 898, 907, 915, 926, 932, 939,
        944, 949, 953, 957, 961, 965, 968, 971, 981, 987, 990, 997, 998, 1002, 1005, 1008, 1014, 1014, 1014, 1014, 1014, 1014, 1014, 1014 };
    private static final int[] KODAK_GOLD_200_TABLE = {
        20, 21, 23, 25, 30, 35, 41, 53, 60, 68, 83, 96, 106, 114, 128, 144, 159, 171, 182, 194, 205, 218, 230, 244,
        261, 276, 291, 304, 316, 331, 346, 363, 390, 419, 449, 476, 501, 526, 549, 576, 597, 614, 630, 650, 669, 690, 714, 734,
        760, 788, 820, 853, 868, 880, 895, 910, 929, 942, 945, 949, 953, 960, 965, 972, 982, 984, 987, 991, 997, 1001, 1002, 1003,
        1004, 1006, 1008, 1008, 1009, 1009, 1010, 1010, 1011, 1012, 1012, 1012, 1012, 1012, 1013, 1013, 1013, 1013, 1013, 1013, 1013, 1013, 1013, 1013 };
    private static final int[] KODAK_ULTRAMAX_400_TABLE = {
        37, 45, 53, 62, 71, 79, 89, 99, 109, 118, 131, 143, 157, 168, 181, 195, 210, 222, 236, 248, 260, 275, 287, 300,
        316, 330, 345, 357, 370, 384, 396, 411, 434, 455, 479, 503, 522, 540, 555, 571, 588, 605, 620, 635, 647, 663, 677, 690,
        714, 740, 764, 782, 801, 819, 836, 852, 867, 881, 893, 905, 914, 923, 931, 937, 949, 959, 967, 974, 980, 983, 987, 989,
        991, 992, 994, 995, 996, 997, 997, 999, 1001, 1003, 1004, 1004, 1006, 1008, 1008, 1009, 1012, 1012, 1012, 1012, 1012, 1012, 1012, 1012 };
    private static final int[] KODAK_COLORPLUS_200_TABLE = {
        17, 25, 35, 46, 57, 69, 81, 94, 107, 119, 132, 145, 158, 168, 180, 194, 207, 218, 230, 242, 252, 264, 275, 288,
        302, 315, 327, 338, 348, 360, 371, 384, 403, 422, 443, 464, 480, 495, 508, 522, 535, 549, 560, 572, 583, 594, 605, 615,
        636, 656, 674, 691, 707, 721, 734, 746, 758, 769, 779, 790, 798, 807, 814, 822, 835, 848, 859, 871, 882, 892, 902, 910,
        917, 923, 929, 935, 940, 945, 950, 955, 969, 978, 984, 991, 995, 1000, 1005, 1009, 1019, 1019, 1019, 1019, 1019, 1019, 1019, 1019 };
    private static final int[] KODAK_EKTAR_100_TABLE = {
        17, 30, 45, 60, 75, 88, 101, 115, 129, 138, 147, 160, 170, 179, 188, 199, 207, 217, 223, 233, 239, 248, 257, 265,
        275, 285, 295, 304, 313, 323, 332, 344, 363, 385, 409, 434, 452, 466, 480, 492, 504, 516, 526, 536, 543, 553, 562, 569,
        588, 603, 621, 636, 649, 663, 677, 686, 698, 710, 717, 728, 734, 743, 748, 755, 766, 776, 785, 794, 802, 814, 821, 827,
        835, 839, 845, 852, 858, 863, 870, 875, 893, 907, 919, 931, 943, 955, 965, 977, 1017, 1017, 1017, 1017, 1017, 1017, 1017, 1017 };
    private static final int[] KODAK_EKTACHROME_TABLE = {
        9, 17, 26, 37, 49, 60, 74, 87, 100, 111, 123, 137, 149, 160, 172, 183, 196, 207, 215, 226, 236, 247, 256, 266,
        281, 293, 305, 316, 326, 337, 349, 363, 380, 398, 419, 438, 454, 469, 482, 496, 510, 524, 537, 550, 561, 573, 584, 595,
        616, 636, 655, 672, 688, 702, 717, 728, 742, 755, 764, 776, 786, 794, 803, 811, 825, 840, 851, 865, 875, 888, 897, 907,
        913, 920, 926, 932, 937, 942, 948, 951, 964, 972, 979, 985, 989, 993, 999, 1004, 1020, 1020, 1020, 1020, 1020, 1020, 1020, 1020 };
    private static final int[] KODAK_KODACHROME_64_TABLE = {
        5, 9, 16, 22, 31, 39, 51, 62, 72, 82, 92, 106, 121, 133, 145, 160, 175, 187, 198, 211, 223, 237, 252, 268,
        290, 310, 329, 346, 361, 377, 389, 403, 422, 442, 463, 482, 497, 512, 523, 535, 548, 561, 570, 581, 592, 600, 610, 619,
        636, 653, 669, 683, 696, 708, 720, 730, 741, 751, 760, 769, 778, 785, 792, 799, 811, 823, 834, 845, 855, 865, 874, 882,
        889, 895, 901, 907, 912, 917, 923, 928, 945, 957, 964, 971, 977, 983, 990, 997, 1020, 1020, 1020, 1020, 1020, 1020, 1020, 1020 };
    private static final int[] KODAK_VISION3_500T_TABLE = {
        21, 25, 32, 40, 51, 63, 76, 92, 105, 117, 132, 147, 161, 172, 186, 202, 217, 229, 242, 254, 264, 276, 287, 299,
        315, 328, 341, 353, 363, 376, 388, 402, 423, 446, 469, 489, 508, 526, 542, 561, 576, 590, 601, 615, 628, 642, 656, 670,
        692, 715, 737, 758, 775, 790, 807, 821, 838, 851, 861, 870, 878, 888, 895, 903, 916, 924, 933, 943, 953, 961, 965, 970,
        975, 980, 984, 986, 988, 990, 993, 995, 1001, 1004, 1006, 1008, 1009, 1010, 1011, 1011, 1013, 1013, 1013, 1013, 1013, 1013, 1013, 1013 };
    private static final int[] KODAK_VISION_200T_TABLE = {
        43, 48, 56, 66, 82, 100, 122, 147, 169, 189, 211, 233, 254, 271, 288, 306, 323, 338, 353, 367, 379, 390, 401, 413,
        428, 442, 455, 466, 476, 487, 497, 509, 527, 546, 566, 583, 597, 611, 622, 636, 647, 657, 665, 675, 685, 695, 705, 716,
        732, 747, 764, 780, 792, 803, 814, 825, 838, 848, 855, 861, 867, 874, 880, 886, 896, 903, 909, 918, 927, 934, 938, 943,
        948, 953, 957, 960, 962, 964, 967, 969, 977, 982, 985, 988, 990, 994, 995, 995, 999, 999, 999, 999, 999, 999, 999, 999 };
    /** Canon EOS Picture Styles (Standard, Portrait, Faithful) fitted via tools/fit-kodak-canon-isp.py. */
    private static final int[] CANON_STANDARD_TABLE = {
        21, 31, 43, 55, 68, 80, 93, 107, 121, 134, 147, 160, 174, 184, 196, 209, 222, 233, 244, 256, 266, 277, 287, 299,
        313, 324, 335, 346, 356, 367, 377, 389, 407, 425, 445, 464, 480, 494, 507, 520, 533, 546, 557, 569, 580, 591, 601, 612,
        633, 653, 671, 688, 703, 717, 730, 742, 754, 765, 775, 785, 793, 802, 809, 816, 830, 842, 853, 865, 875, 885, 895, 903,
        910, 916, 922, 928, 933, 938, 943, 947, 961, 969, 976, 982, 987, 992, 997, 1001, 1011, 1011, 1011, 1011, 1011, 1011, 1011, 1011 };
    private static final int[] CANON_PORTRAIT_TABLE = {
        30, 42, 57, 72, 87, 101, 117, 133, 148, 162, 176, 191, 205, 216, 228, 242, 256, 267, 278, 289, 299, 310, 321, 332,
        345, 356, 367, 377, 387, 397, 407, 418, 435, 452, 470, 488, 502, 515, 526, 538, 550, 562, 572, 583, 593, 603, 612, 622,
        640, 658, 675, 690, 705, 717, 730, 740, 752, 762, 772, 781, 789, 797, 804, 811, 824, 836, 847, 858, 868, 878, 888, 896,
        903, 909, 915, 921, 926, 931, 936, 940, 955, 964, 971, 978, 983, 988, 993, 997, 1008, 1008, 1008, 1008, 1008, 1008, 1008, 1008 };
    private static final int[] CANON_FAITHFUL_TABLE = {
        27, 39, 53, 67, 81, 95, 110, 126, 141, 154, 168, 182, 196, 207, 218, 232, 245, 255, 266, 276, 286, 296, 306, 316,
        329, 339, 349, 358, 367, 377, 386, 397, 413, 428, 445, 461, 475, 487, 497, 509, 520, 532, 542, 552, 562, 572, 582, 592,
        610, 629, 646, 662, 677, 690, 703, 715, 727, 738, 748, 758, 767, 776, 783, 791, 805, 818, 830, 842, 854, 865, 875, 885,
        893, 899, 906, 913, 918, 924, 930, 935, 951, 962, 970, 977, 983, 989, 995, 1000, 1013, 1013, 1013, 1013, 1013, 1013, 1013, 1013 };
    private static final int[][] TABLES = {
        MOVIE_TABLE, STILL_TABLE, CINE1_TABLE, CINE2_TABLE, CINE3_TABLE, CINE4_TABLE, ITU709_800_TABLE,
        FUJI_PROVIA_TABLE, FUJI_VELVIA_TABLE, FUJI_ASTIA_TABLE, FUJI_CLASSIC_CHROME_TABLE, FUJI_CLASSIC_NEG_TABLE,
        FUJI_NOSTALGIC_NEG_TABLE, FUJI_REALA_ACE_TABLE, FUJI_PRO_NEG_STD_TABLE, FUJI_PRO_NEG_HI_TABLE,
        FUJI_ETERNA_TABLE, FUJI_BLEACH_BYPASS_TABLE,
        FFILM_PRO_400H_TABLE, FFILM_FORTIA_50_TABLE, FFILM_SUPERIA_400_TABLE, FFILM_C200_TABLE,
        FFILM_NATURA_1600_TABLE, HASSEL_HNCS_TABLE, LEICA_CONTEMPORARY_TABLE, LEICA_CLASSIC_TABLE,
        LEICA_ETERNAL_TABLE, GR_POSITIVE_FILM_TABLE, GR_NEGATIVE_FILM_TABLE, GR_BLEACH_BYPASS_TABLE,
        GR_RETRO_TABLE, GR_CROSS_PROCESS_TABLE,
        KODAK_PORTRA_160_TABLE, KODAK_PORTRA_400_TABLE, KODAK_PORTRA_800_TABLE, KODAK_GOLD_200_TABLE,
        KODAK_ULTRAMAX_400_TABLE, KODAK_COLORPLUS_200_TABLE, KODAK_EKTAR_100_TABLE, KODAK_EKTACHROME_TABLE,
        KODAK_KODACHROME_64_TABLE, KODAK_VISION3_500T_TABLE, KODAK_VISION_200T_TABLE,
        CANON_STANDARD_TABLE, CANON_PORTRAIT_TABLE, CANON_FAITHFUL_TABLE
    };

    /** whether a curve is one of Sony's tables rather than a published formula */
    static boolean isTable(int curve) { return curve >= MOVIE && curve < CURVES; }

    /** a table curve between its knots: linear, as the ISP interpolates; held flat before the first knot and after the last */
    static double tableCode(int[] t, double r) {
        double x = r * GREY_KNOT / 0.18;
        if (x <= KNOTS[0]) return t[0];
        for (int i = 1; i < 96; i++)
            if (x <= KNOTS[i]) return t[i - 1] + (t[i] - t[i - 1]) * (x - KNOTS[i - 1]) / (KNOTS[i] - KNOTS[i - 1]);
        return t[95];
    }

    /** the base curve's output, 10-bit code value (a formula's not clipped), for a scene reflectance */
    static double curveCode(int curve, double r) {
        switch (curve) {
            case SLOG2: return 64 + 876 * slog2(r);                  // S-Log2 is specified in legal range
            case SLOG3: return slog3(r) * 1023;                       // S-Log3 is code values already
            case ITU709: return rec709(r) * 1023;
            case HLG: return hlg(r * HLG_WHITE) * 1023;
            default:
                if (isTable(curve)) return tableCode(TABLES[curve - MOVIE], r);
                throw new IllegalArgumentException("curve " + curve);
        }
    }

    /** Sony's knee: above the point, highlights rise at 1/4 the slope, slope -5..+5 halving or doubling that */
    static double kneeSlope(int slope) { return 0.25 * Math.pow(2, slope / (double) SLOPE_MAX); }
    /** black gamma's exponent on its range: +7 lifts the shadows, -7 sinks them */
    static double blackGammaExponent(int level) { return Math.pow(2, -0.6 * level / BGAMMA_MAX); }
    /** the S-curve's slope at middle grey: +7 about 1.5x, -7 about 0.66x */
    static double contrastSlope(int c) { return Math.pow(2, 0.6 * c / CONTRAST_MAX); }
    /** black level: 10-bit code values per step at black, fading to none at white */
    static final double BLACK_STEP = 3;

    /**
     * One output code value through the adjustments, in the order a Sony Picture Profile applies them: knee on the
     * curve's own values, then black gamma, the S-curve around middle grey ({@code grey}, the code it would have), and
     * black level last. Each keeps 0 and 1023 where they are, so a neutral look is the curve itself.
     */
    static double adjust(Look l, double code, double grey) {
        if (l.knee != KNEE_OFF) {
            double kp = l.knee / 100.0 * 1023;
            if (code > kp) code = kp + (code - kp) * kneeSlope(l.slope);
        }
        code = Math.max(0, Math.min(1023, code));
        if (l.blackGamma != 0) {
            double top = RANGE_TOP[l.range] * 1023;
            if (code < top) code = top * Math.pow(code / top, blackGammaExponent(l.blackGamma));
        }
        if (l.contrast != 0) {
            double g = contrastSlope(l.contrast), p = Math.max(1, Math.min(1022, grey));
            code = code < p ? p * Math.pow(code / p, g) : 1023 - (1023 - p) * Math.pow((1023 - code) / (1023 - p), g);
        }
        if (l.black != 0) code += l.black * BLACK_STEP * (1 - code / 1023);
        return code;
    }

    /** the 10-bit output of each knot for a look (no look: null) */
    static int[] gamma(Look l) {
        if (l == null) return null;
        double grey = 0;
        if (l.contrast != 0) {                                        // the pivot: grey after knee and black gamma
            Look before = new Look(l.curve, l.gamut, 0, l.blackGamma, l.range, l.knee, l.slope, 0, 0, 0);
            grey = adjust(before, curveCode(l.curve, 0.18), 0);
        }
        int[] out = new int[96];
        for (int i = 0; i < 96; i++) {
            double r = 0.18 * KNOTS[i] / GREY_KNOT;
            double code = adjust(l, curveCode(l.curve, r), grey);
            out[i] = (int) Math.max(0, Math.min(1023, Math.round(code)));
            if (i > 0 && out[i] < out[i - 1]) out[i] = out[i - 1];         // monotone: the ISP interpolates between knots
        }
        return out;
    }

    // ------------------------------------------------------------ gamut: 3x3 from BT.709 (the camera's own output) to the target
    static final double[] D65 = { 0.3127, 0.3290 };
    static final double[][] P709 = { { 0.64, 0.33 }, { 0.30, 0.60 }, { 0.15, 0.06 } };
    static final double[][] SGAMUT3_XY = { { 0.730, 0.280 }, { 0.140, 0.855 }, { 0.100, -0.050 } };   // = S-Gamut primaries
    static final double[][] SGAMUT3_CINE_XY = { { 0.766, 0.275 }, { 0.225, 0.800 }, { 0.089, -0.087 } };
    static final double[][] BT2020_XY = { { 0.708, 0.292 }, { 0.170, 0.797 }, { 0.131, 0.046 } };

    static double[][] primaries(int gamut) {
        switch (gamut) {
            case SGAMUT3: return SGAMUT3_XY;                         // S-Gamut has the same primaries
            case SGAMUT3_CINE: return SGAMUT3_CINE_XY;
            case BT2020: return BT2020_XY;
            default: return P709;
        }
    }

    /** RGB → XYZ of a set of primaries and a white point */
    static double[][] rgbToXyz(double[][] prim, double[] white) {
        double[][] m = new double[3][3];
        for (int j = 0; j < 3; j++) {
            double x = prim[j][0], y = prim[j][1];
            m[0][j] = x / y; m[1][j] = 1; m[2][j] = (1 - x - y) / y;
        }
        double[] w = { white[0] / white[1], 1, (1 - white[0] - white[1]) / white[1] };
        double[][] inv = inverse(m);
        for (int j = 0; j < 3; j++) {
            double s = inv[j][0] * w[0] + inv[j][1] * w[1] + inv[j][2] * w[2];
            for (int i = 0; i < 3; i++) m[i][j] *= s;
        }
        return m;
    }

    /**
     * Fitted 3x3 colour-science matrices (Q14, row-major, rows sum to 16384 so white stays white) matching Fujifilm
     * Film Simulation 3D LUTs under CIEDE2000. Generated by tools/fit-fuji-isp.py; do not edit by hand.
     */
    private static final int[][] FUJI_MATRICES_Q14 = {
        { 20191, -6469, 2662, 504, 14606, 1274, 674, -1588, 17298 },   // G_FUJI_PROVIA
        { 23424, -10340, 3300, 42, 15980, 362, 104, -4606, 20886 },    // G_FUJI_VELVIA
        { 19340, -4031, 1075, 500, 14866, 1018, 799, -1310, 16895 },   // G_FUJI_ASTIA
        { 17721, -2781, 1444, 1212, 13214, 1958, 1140, 539, 14705 },   // G_FUJI_CLASSIC_CHROME
        { 14985, -3538, 4937, 589, 12387, 3408, -208, 3743, 12849 },   // G_FUJI_CLASSIC_NEG
        { 15494, -662, 1552, 668, 12903, 2813, -1036, 2686, 14734 },   // G_FUJI_NOSTALGIC_NEG (paired with WB A2)
        { 15119, 66, 1199, 1133, 14057, 1194, 937, 766, 14681 },       // G_FUJI_REALA_ACE
        { 16790, -2570, 2164, 539, 14278, 1567, 1078, -737, 16043 },   // G_FUJI_PRO_NEG_STD
        { 17141, -3041, 2284, 657, 14574, 1153, 1148, -1235, 16471 },  // G_FUJI_PRO_NEG_HI
        { 16311, -1750, 1823, 534, 14222, 1628, 220, 703, 15461 },     // G_FUJI_ETERNA
        { 11388, 2104, 2892, 1550, 12351, 2483, 1304, 4512, 10568 },   // G_FUJI_BLEACH_BYPASS
        { 15067, -1094, 2411, 479, 14860, 1045, -86, 995, 15475 },   // G_FFILM_PRO_400H
        { 15773, 1463, -852, -302, 16668, 18, -223, -1946, 18553 },   // G_FFILM_FORTIA_50
        { 12859, 2114, 1411, 759, 14542, 1083, -118, 3334, 13168 },   // G_FFILM_SUPERIA_400
        { 13220, 3910, -746, -2170, 18810, -256, -1446, 1118, 16712 },   // G_FFILM_C200
        { 14675, 3765, -2056, -974, 16674, 684, -28, 4192, 12220 },   // G_FFILM_NATURA_1600
        { 16447, 104, -167, 285, 15961, 138, -195, -244, 16823 },   // G_HASSEL_HNCS
        { 16110, 679, -405, -16, 16510, -110, -48, 1854, 14578 },   // G_LEICA_CONTEMPORARY
        { 13675, 3446, -737, 535, 15191, 658, 208, 4215, 11961 },   // G_LEICA_CLASSIC
        { 16831, 886, -1333, -909, 17677, -384, -486, -1240, 18110 },   // G_LEICA_ETERNAL
        { 17924, -29, -1511, -1594, 18879, -901, -938, -896, 18218 },   // G_GR_POSITIVE_FILM
        { 15640, 1114, -370, -313, 15582, 1115, 276, 503, 15605 },   // G_GR_NEGATIVE_FILM
        { 14194, 1352, 838, 1282, 13719, 1383, 1442, 805, 14137 },   // G_GR_BLEACH_BYPASS
        { 10696, 3555, 2133, 2561, 11982, 1841, 2176, 4038, 10170 },   // G_GR_RETRO
        { 18769, -2736, 351, -176, 16943, -383, 833, -37, 15588 },   // G_GR_CROSS_PROCESS
        { 13828, 630, 1926, 617, 13673, 2094, -22, 561, 15845 },   // G_KODAK_PORTRA_160
        { 15963, -932, 1353, 480, 14771, 1133, -118, 1880, 14622 },   // G_KODAK_PORTRA_400
        { 15832, -715, 1267, 540, 15464, 380, -242, 520, 16106 },   // G_KODAK_PORTRA_800
        { 11840, 2910, 1634, -822, 13259, 3947, -345, -1776, 18505 },   // G_KODAK_GOLD_200
        { 17725, -1592, 251, 72, 16335, -23, -225, -1553, 18162 },   // G_KODAK_ULTRAMAX_400
        { 15861, 1226, -703, -609, 16864, 129, -1099, -159, 17642 },   // G_KODAK_COLORPLUS_200
        { 17961, -1936, 359, 488, 15162, 734, -364, 2441, 14307 },   // G_KODAK_EKTAR_100
        { 12518, 5352, -1486, -1820, 17546, 658, -309, 4122, 12571 },   // G_KODAK_EKTACHROME
        { 13776, 3680, -1072, -171, 17178, -623, -401, 5856, 10929 },   // G_KODAK_KODACHROME_64
        { 10573, 4665, 1146, -108, 13175, 3317, -104, -2367, 18855 },   // G_KODAK_VISION3_500T
        { 12383, 4227, -226, 412, 11853, 4119, 92, 395, 15897 },   // G_KODAK_VISION_200T
        { 18097, -1064, -649, -670, 17294, -240, 450, -643, 16577 },   // G_CANON_STANDARD
        { 16534, 0, -150, -34, 16241, 177, 1260, 608, 14516 },   // G_CANON_PORTRAIT
        { 16119, 254, 11, 130, 16100, 154, 355, 814, 15215 },   // G_CANON_FAITHFUL
    };

    /** whether a colour mode is a fitted 3x3 matrix table rather than a published primaries gamut */
    static boolean isMatrixTable(int gamut) { return gamut >= G_FUJI_PROVIA && gamut < GAMUTS; }

    /** the matrix from BT.709 RGB to a colour mode: inv(M_target) · M_709 for gamuts, or the fitted 3x3 table */
    static double[][] gamut(int g) {
        if (isMatrixTable(g)) {
            int[] q = FUJI_MATRICES_Q14[g - G_FUJI_PROVIA];
            return new double[][] {
                { q[0] / 16384.0, q[1] / 16384.0, q[2] / 16384.0 },
                { q[3] / 16384.0, q[4] / 16384.0, q[5] / 16384.0 },
                { q[6] / 16384.0, q[7] / 16384.0, q[8] / 16384.0 },
            };
        }
        return multiply(inverse(rgbToXyz(primaries(g), D65)), rgbToXyz(P709, D65));
    }

    /**
     * A colour mode's luminance weights: the Y row of its RGB → XYZ matrix, what saturation keeps. Saturation runs on
     * the colour mode's own RGB, so BT.709's weights there would brighten or darken colours (S-Gamut3 blue 2.4x at -32).
     */
    static double[] luma(int gamut) { return rgbToXyz(primaries(gamut), D65)[1]; }
    /** colour phase: degrees of hue rotation per step */
    static final double PHASE_DEGREES = 3;

    /** saturation -32..+32: -32 is black and white, +32 twice the colour; grey stays grey */
    static double[][] saturation(int sat, int gamut) {
        double s = 1 + sat / (double) SAT_MAX;
        double[] y = luma(gamut);
        double[][] m = new double[3][3];
        for (int i = 0; i < 3; i++) for (int j = 0; j < 3; j++) m[i][j] = (1 - s) * y[j] + (i == j ? s : 0);
        return m;
    }

    /** colour phase: a rotation of every hue about the grey axis; grey stays grey */
    static double[][] phase(int steps) {
        double a = Math.toRadians(steps * PHASE_DEGREES), c = Math.cos(a), s = Math.sin(a) / Math.sqrt(3), k = (1 - c) / 3;
        return new double[][] { { c + k, k - s, k + s }, { k + s, c + k, k - s }, { k - s, k + s, c + k } };
    }

    /** the whole colour side of a look: gamut, then phase, then saturation */
    static double[][] matrix(Look l) { return multiply(saturation(l.sat, l.gamut), multiply(phase(l.phase), gamut(l.gamut))); }

    /** the look's matrix in Q14, row-major (the helper multiplies the camera's stock matrix by it) */
    static int[] matrixQ14(Look l) {
        double[][] t = matrix(l);
        int[] q = new int[9];
        for (int i = 0; i < 9; i++) q[i] = (int) Math.round(t[i / 3][i % 3] * 16384);
        for (int r = 0; r < 3; r++) q[r * 4] += 16384 - (q[r * 3] + q[r * 3 + 1] + q[r * 3 + 2]);   // rows sum to 1: white stays white
        return q;
    }

    static double[][] multiply(double[][] a, double[][] b) {
        double[][] m = new double[3][3];
        for (int i = 0; i < 3; i++) for (int j = 0; j < 3; j++) for (int k = 0; k < 3; k++) m[i][j] += a[i][k] * b[k][j];
        return m;
    }

    static double[][] inverse(double[][] m) {
        double a = m[0][0], b = m[0][1], c = m[0][2], d = m[1][0], e = m[1][1], f = m[1][2], g = m[2][0], h = m[2][1], i = m[2][2];
        double det = a * (e * i - f * h) - b * (d * i - f * g) + c * (d * h - e * g);
        return new double[][] {
            { (e * i - f * h) / det, (c * h - b * i) / det, (b * f - c * e) / det },
            { (f * g - d * i) / det, (a * i - c * g) / det, (c * d - a * f) / det },
            { (d * h - e * g) / det, (b * g - a * h) / det, (a * e - b * d) / det } };
    }

    // ------------------------------------------------------------ the helper's input file
    static final int FILE_VERSION = 1, FILE_VERSION_LUT3D = 2, F_GAMMA = 1, F_MATRIX = 2, F_LUT3D = 4;
    /** profile.bin v1: "RLPP", version, flags, 96 gamma words, 9 Q14 matrix words; v2 appends 405 packed 3D LUT words */
    static final int FILE_SIZE = 4 + 4 + 4 + 96 * 4 + 9 * 4;
    static final int FILE_SIZE_LUT3D = FILE_SIZE + IspLut3D.NODES * 4;

    static byte[] encode(Look l) {
        if (l == null || l.problem() != null) throw new IllegalArgumentException("no look: " + l);
        byte[] d = IspLut3D.deltas(l.gamut);
        boolean hasLut = d != null;
        byte[] b = new byte[hasLut ? FILE_SIZE_LUT3D : FILE_SIZE];
        b[0] = 'R'; b[1] = 'L'; b[2] = 'P'; b[3] = 'P';
        int o = put(b, 4, hasLut ? FILE_VERSION_LUT3D : FILE_VERSION);
        o = put(b, o, hasLut ? (F_GAMMA | F_MATRIX | F_LUT3D) : (F_GAMMA | F_MATRIX));
        for (int g : gamma(l)) o = put(b, o, g);
        for (int t : matrixQ14(l)) o = put(b, o, t);
        if (hasLut) for (int w : IspLut3D.packHardwareWords(d)) o = put(b, o, w);
        return b;
    }
    private static int put(byte[] b, int o, int v) {
        b[o] = (byte) v; b[o + 1] = (byte) (v >> 8); b[o + 2] = (byte) (v >> 16); b[o + 3] = (byte) (v >> 24);
        return o + 4;
    }

    // ------------------------------------------------------------ the root command and its answer
    /** the root shell lives outside Android's root: what the app sees as /x it sees as /android/x */
    static final String ROOT_PREFIX = "/android";
    /** the platform's shell takes 255 characters at most */
    static final int MAX_COMMAND = 255;

    /** "ping", "apply", "off", "status" or "probe": the line the root shell runs; null when it would be too long */
    static String command(String helper, String op, String dir) {
        String cmd = ROOT_PREFIX + helper + " " + op + " " + ROOT_PREFIX + dir;
        return cmd.length() <= MAX_COMMAND ? cmd : null;
    }

    /**
     * The keep-alive command: apply once, then reapply every 2 s for about 2 minutes. The loop keeps the OSAL shell (and
     * the CPU) alive; {@code reapply} is a no-op when gamma already matches. A {@code stop} file (Off) or {@code app}
     * file (the app is open and needs the shell) ends it within 2 s. Null when too long.
     */
    static String bootCommand(String helper, String dir) {
        String h = ROOT_PREFIX + helper, d = ROOT_PREFIX + dir;
        String cmd = "h=" + h + ";d=" + d + ";$h apply $d;for a in 1 2 3 4 5 6;do for b in 1 2 3 4 5 6 7 8 9 0;do sleep 2;[ -f $d/stop -o -f $d/app ]&&exit;$h reapply $d;done;done";
        return cmd.length() <= MAX_COMMAND ? cmd : null;
    }

    /** polls (of the app's 250 ms) with no log before a command counts as dropped, and how often it is sent again */
    static final int RESEND_POLLS = 4, RESENDS = 12;

    /**
     * Whether to send the helper's command again: the helper writes its log first thing, so none after
     * {@link #RESEND_POLLS} polls means the shell was busy (it runs one command at a time) and dropped it.
     */
    static boolean resend(String log, int polls, int resends) {
        return log == null && polls >= RESEND_POLLS && resends < RESENDS;
    }

    /**
     * Polls (of 250 ms) the app waits for the helper's answer: {@link #WAIT_POLLS} while there is no log, {@link
     * #RUNNING_POLLS} once the helper has written one. A row whose base is not where it expects makes the helper search
     * all of RAM, which takes far longer than an apply (the A5100's 1 GB), and an answer that comes late is not "no
     * answer from the shell".
     */
    static final int WAIT_POLLS = 20, RUNNING_POLLS = 240;

    /** whether to look at the helper's log again: no complete result yet, and not waited out */
    static boolean keepWaiting(String log, int polls) {
        return result(log) == R_PENDING && polls < (log == null ? WAIT_POLLS : RUNNING_POLLS);
    }

    /** what the helper's log says */
    static final int R_PENDING = 0, R_OK = 1, R_OFF = 2, R_PONG = 3, R_REFUSED = 4, R_MISMATCH = 5, R_ERROR = 6, R_STATUS = 7, R_PROBE = 8;

    /** the outcome in a log; R_PENDING while there is no complete RESULT line yet (the helper still running, or never started) */
    static int result(String log) {
        String line = resultLine(log);
        if (line == null) return R_PENDING;
        if (line.equals("OK")) return R_OK;
        if (line.equals("OFF")) return R_OFF;
        if (line.startsWith("PONG")) return R_PONG;
        if (line.startsWith("REFUSE")) return R_REFUSED;
        if (line.startsWith("MISMATCH")) return R_MISMATCH;
        if (line.startsWith("STATUS")) return R_STATUS;
        if (line.startsWith("PROBE")) return R_PROBE;
        return R_ERROR;
    }

    /** the text after "RESULT " on the log's complete last result line; null when there is none */
    static String resultLine(String log) {
        if (log == null) return null;
        int at = log.lastIndexOf("RESULT ");
        if (at < 0 || (at > 0 && log.charAt(at - 1) != '\n')) return null;
        int end = log.indexOf('\n', at);
        return end < 0 ? null : log.substring(at + 7, end).trim();
    }
}
