package gg.kai.body.decide;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

class TreesTest {
    private static final int TOP = 320;

    @Test
    void aTreeStandsInTheOpen() {
        assertFalse(Trees.buried(70, TOP, y -> false));
    }

    @Test
    void aMineshaftPillarIsNotATree() {
        assertTrue(Trees.buried(18, TOP, y -> y > 25 && y < 73)); // Hoehle darueber, dann Berg
    }

    @Test
    void aSunkenShipIsNotATree() {
        assertTrue(Trees.buried(40, TOP, y -> y < 63)); // 22 Bloecke Wasser
    }

    @Test
    void aBitOfEarthOrShallowWaterIsFine() {
        assertFalse(Trees.buried(60, TOP, y -> y <= 63));
        assertTrue(Trees.buried(60, TOP, y -> y <= 64));
    }
}
