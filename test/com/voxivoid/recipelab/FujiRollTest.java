package com.voxivoid.recipelab;

import org.junit.jupiter.api.Test;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

import static org.junit.jupiter.api.Assertions.*;

class FujiRollTest {

    @Test void partitionsAllBuiltInRecipesExactlyOnce() {
        Library lib = new Library();
        List<Integer> noFavs = Collections.emptyList();
        Set<Integer> seen = new HashSet<Integer>();
        for (int c = FujiRoll.CAT_FUJI; c < FujiRoll.CATS; c++) {
            int n = FujiRoll.count(c, noFavs, lib);
            assertTrue(n > 0, "category " + FujiRoll.shortName(c) + " should not be empty");
            for (int k = 0; k < n; k++) {
                int idx = FujiRoll.recipeAt(c, k, noFavs, lib);
                assertTrue(idx >= 0 && idx < Recipes.ALL.length, "valid built-in index");
                assertTrue(seen.add(idx), "duplicate built-in recipe index " + idx);
                assertEquals(k, FujiRoll.positionIn(c, idx, noFavs, lib));
            }
        }
        assertEquals(Recipes.ALL.length, seen.size(), "every built-in recipe must appear in exactly one roll");
    }

    @Test void fujiAndCustomBadgesAreShortAndDistinct() {
        assertEquals("STD", FujiRoll.badgeCode(Recipes.ALL[findByName("Provia")]));
        assertEquals("V", FujiRoll.badgeCode(Recipes.ALL[findByName("Velvia")]));
        assertEquals("CC", FujiRoll.badgeCode(Recipes.ALL[findByName("Classic Chrome")]));
        assertEquals("NC", FujiRoll.badgeCode(Recipes.ALL[findByName("Classic Negative")]));
        assertEquals("NN", FujiRoll.badgeCode(Recipes.ALL[findByName("Nostalgic Neg")]));
        assertEquals("HNCS", FujiRoll.badgeCode(Recipes.ALL[findByName("Hasselblad HNCS Natural")]));

        Recipes.Recipe customSlot = new Recipes.Recipe(Recipes.CUSTOM, "Kodak 2383", Recipes.STD, 0, 0, 0, 1, 0, 0, 0,
                0, 0, Recipes.DRO_OFF, 0, new IspProfiles.Look(IspProfiles.LUT_01, IspProfiles.G_LUT_01));
        assertEquals("L01", FujiRoll.badgeCode(customSlot));

        for (Recipes.Recipe r : Recipes.ALL) {
            String code = FujiRoll.badgeCode(r);
            assertTrue(code.length() >= 1 && code.length() <= 4, "badge too long for " + r.name + ": " + code);
        }
    }

    @Test void dualDialScancodesAreSeparatedForA6000() {
        assertEquals(+1, Keys.wheelTurn(Keys.K_WHEEL_CW));
        assertEquals(-1, Keys.wheelTurn(Keys.K_WHEEL_CCW));
        assertEquals(+1, Keys.wheelTurn(Keys.K_DIAL2_CW));
        assertEquals(-1, Keys.wheelTurn(Keys.K_DIAL2_CCW));
        assertEquals(0, Keys.wheelTurn(Keys.K_DIAL_CW));
        assertEquals(0, Keys.wheelTurn(Keys.K_DIAL_CCW));

        assertEquals(+1, Keys.dialTurn(Keys.K_DIAL_CW));
        assertEquals(-1, Keys.dialTurn(Keys.K_DIAL_CCW));
        assertEquals(0, Keys.dialTurn(Keys.K_DIAL2_CW));
        assertEquals(0, Keys.dialTurn(Keys.K_DIAL2_CCW));
        assertEquals(0, Keys.dialTurn(Keys.K_WHEEL_CW));
        assertEquals(0, Keys.dialTurn(Keys.K_WHEEL_CCW));
    }

    @Test void singleRotaryBodiesRouteSoleWheelToInnerFilmRoll() {
        assertTrue(Keys.singleRotaryModel("ILCE-5000"));
        assertTrue(Keys.singleRotaryModel("ILCE-5100"));
        assertTrue(Keys.singleRotaryModel("DSC-HX60V"));
        assertFalse(Keys.singleRotaryModel("ILCE-6000"));
        assertFalse(Keys.singleRotaryModel("ILCE-6300"));
        assertFalse(Keys.singleRotaryModel("DSC-RX100M3"));

        // A5000 / A5100 sole rear wheel emits DIAL_1 (525/526): must scroll films, not categories
        assertEquals(+1, Keys.fujiWheelTurn(Keys.K_DIAL_CW, true));
        assertEquals(-1, Keys.fujiWheelTurn(Keys.K_DIAL_CCW, true));
        assertEquals(0, Keys.fujiDialTurn(Keys.K_DIAL_CW, true));

        // Dual-dial bodies (A6000 / A6300 / A7 / RX100) keep separate inner wheel vs outer dial
        assertEquals(0, Keys.fujiWheelTurn(Keys.K_DIAL_CW, false));
        assertEquals(+1, Keys.fujiDialTurn(Keys.K_DIAL_CW, false));
        assertEquals(+1, Keys.fujiWheelTurn(Keys.K_DIAL2_CW, false));
    }

    @Test void categoryAndItemNavigationWrapCleanly() {
        Library lib = new Library();
        List<Integer> favs = new ArrayList<Integer>(Arrays.asList(0, 10));
        assertEquals(FujiRoll.CAT_SONY, FujiRoll.nextCategory(FujiRoll.CAT_FAV, -1));
        assertEquals(FujiRoll.CAT_FAV, FujiRoll.nextCategory(FujiRoll.CAT_SONY, +1));
        assertEquals(-1, FujiRoll.landing(FujiRoll.CAT_LUT, favs, lib));
        assertEquals(0, FujiRoll.landing(FujiRoll.CAT_FAV, favs, lib));
        assertEquals(10, FujiRoll.nextIn(FujiRoll.CAT_FAV, 0, +1, favs, lib));
        assertEquals(0, FujiRoll.nextIn(FujiRoll.CAT_FAV, 10, +1, favs, lib));
    }

    private static int findByName(String name) {
        for (int i = 0; i < Recipes.ALL.length; i++) if (Recipes.ALL[i].name.equals(name)) return i;
        fail("missing recipe " + name);
        return -1;
    }
}
