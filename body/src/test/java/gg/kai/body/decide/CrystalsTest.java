package gg.kai.body.decide;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import gg.kai.body.decide.Crystals.Crystal;
import java.util.List;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

/** E9.2: welcher Kristall zuerst, und von wo aus schießen. */
class CrystalsTest {
    private static final Crystal HIGH_NEAR = new Crystal(20, false);
    private static final Crystal SHOT_FAR = new Crystal(60, true);
    private static final Crystal SHOT_NEAR = new Crystal(40, true);

    @Test
    @DisplayName("erst was er vom Boden abschießen kann, der nächste zuerst, Klettern zuletzt")
    void shootFirst() {
        assertEquals(2, Crystals.first(List.of(HIGH_NEAR, SHOT_FAR, SHOT_NEAR)));
        assertEquals(0, Crystals.first(List.of(HIGH_NEAR)));
    }

    @Test
    @DisplayName("muss er überall hinauf, ist es einfach der nächste")
    void nearestClimb() {
        assertEquals(1, Crystals.first(List.of(new Crystal(60, false), HIGH_NEAR, new Crystal(40, false))));
    }

    @Test
    @DisplayName("ohne Kristalle gibt es nichts zu tun")
    void none() {
        assertEquals(-1, Crystals.first(List.of()));
    }

    @Test
    @DisplayName("so weit weg, dass der Pfeil über die Turmkante kommt")
    void standoff() {
        assertEquals(51, Crystals.standoff(30.38, 3));
        assertEquals(34, Crystals.standoff(18.38, 2));
    }

    @Test
    @DisplayName("auf gleicher Höhe reicht der Abstand, in dem die Explosion nicht mehr weh tut")
    void standoffIsSafe() {
        assertEquals(Crystals.SAFE, Crystals.standoff(0, 2));
    }

    @Test
    @DisplayName("ist der Turm zu hoch, gibt es keinen Platz zum Schießen")
    void tooHigh() {
        assertTrue(Crystals.standoff(90, 3) < 0);
    }
}
