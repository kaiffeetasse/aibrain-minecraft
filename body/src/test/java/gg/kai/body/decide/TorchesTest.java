package gg.kai.body.decide;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.List;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

/** B14.1: Moeglichst wenige Fackeln fuer eine Flaeche. Eine Fackel gibt Licht 14, je Schritt eins weniger. */
class TorchesTest {
    /** Seit 1.18 erscheinen Monster in der Oberwelt nur bei Blocklicht 0, Licht 1 reicht also. */
    private static final int BRIGHT = 1;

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
    @DisplayName("kaum mehr als eine Fackel je 365 Felder, eine Fackel reicht 13 Schritte weit")
    void few() {
        assertTrue(Torches.place(16, 16).size() <= 3, "16 x 16");
        assertTrue(Torches.place(32, 32).size() <= 7, "32 x 32");
        assertTrue(Torches.place(64, 64).size() <= 18, "64 x 64");
    }

    @Test
    @DisplayName("eine Fackel in der Mitte reicht fuer 27 Felder in einer Reihe")
    void reach() {
        List<int[]> torches = Torches.place(27, 1);
        assertEquals(1, torches.size());
        assertEquals(1, Torches.light(torches, 0, 0));
    }
}
