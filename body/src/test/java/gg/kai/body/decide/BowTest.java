package gg.kai.body.decide;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

/** Sollwerte aus einer getrennten Rechnung: Tempo 3, je Tick 1 Prozent Luftwiderstand und 0,05 Fall. */
class BowTest {
    @Test
    @DisplayName("ein gerader Schuss fällt auf 30 Blöcke um 2,5 Blöcke")
    void arrowDrops() {
        assertEquals(-2.52, Bow.heightAt(0, 30), 0.02);
    }

    @Test
    @DisplayName("Winkel für gleiche Höhe, nach oben und nach unten")
    void pitch() {
        assertEquals(3.14, Bow.pitch(20, 0), 0.05);
        assertEquals(41.24, Bow.pitch(52, 30.38), 0.05);
        assertEquals(35.52, Bow.pitch(32, 18.38), 0.05);
        assertEquals(-7.52, Bow.pitch(40, -10), 0.05);
    }

    @Test
    @DisplayName("außer Reichweite gibt es keinen Winkel")
    void outOfReach() {
        assertTrue(Double.isNaN(Bow.pitch(60, 60)));
    }
}
