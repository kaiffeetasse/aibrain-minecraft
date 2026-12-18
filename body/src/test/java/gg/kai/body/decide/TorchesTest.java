package gg.kai.body.decide;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.List;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

/** B14.1: Moeglichst wenige Fackeln fuer eine Flaeche. Eine Fackel gibt Licht 14, je Schritt eins weniger. */
class TorchesTest {
    private static final int BRIGHT = 8;

    private static void covered(int width, int depth) {
        List<int[]> torches = Torches.place(width, depth);
        for (int x = 0; x < width; x++) {
            for (int z = 0; z < depth; z++) {
                assertTrue(Torches.light(torches, x, z) >= BRIGHT, "dunkel bei " + x + " " + z
                        + " auf " + width + " x " + depth);
            }
        }
    }

    @Test
    @DisplayName("einzelne Fackel sitzt in der Mitte einer kleinen Flaeche")
    void small() {
        List<int[]> torches = Torches.place(7, 7);
        assertEquals(1, torches.size());
        assertEquals(14, Torches.light(torches, 3, 3));
    }

    @Test
    @DisplayName("jede Flaeche wird hell, auch die Ecken")
    void coversEverything() {
        for (int[] size : new int[][]{{1, 1}, {3, 8}, {9, 9}, {16, 16}, {16, 32}, {32, 32}}) {
            covered(size[0], size[1]);
        }
    }

    @Test
    @DisplayName("kaum mehr als eine Fackel je 85 Felder, eine nahe Fackel reicht")
    void few() {
        assertTrue(Torches.place(16, 16).size() <= 8, "16 x 16");
        assertTrue(Torches.place(32, 32).size() <= 20, "32 x 32");
        assertTrue(Torches.place(64, 64).size() <= 66, "64 x 64");
    }
}
