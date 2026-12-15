package gg.kai.body.decide;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import gg.kai.body.decide.Shield.Situation;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

/** U1.1 */
class ShieldTest {
    /** Ein Pfeil kommt, der Schild ist bereit, der Bot isst nicht. */
    private static final Situation ARROW = new Situation(true, true, false, true, false, true, false);

    @Test
    @DisplayName("hebt den Schild, wenn ein Pfeil nah ist")
    void raisesForArrow() {
        assertTrue(Shield.raise(ARROW));
    }

    @Test
    @DisplayName("hebt den Schild nie mitten im Bissen")
    void neverDuringBite() {
        assertFalse(Shield.raise(new Situation(true, true, false, true, false, true, true)));
    }

    @Test
    @DisplayName("laesst den Schild unten, sobald eine Voraussetzung fehlt")
    void needsEverything() {
        assertFalse(Shield.raise(new Situation(false, true, false, true, false, true, false)), "abgeschaltet");
        assertFalse(Shield.raise(new Situation(true, false, false, true, false, true, false)), "kein Schild");
        assertFalse(Shield.raise(new Situation(true, true, true, true, false, true, false)), "Abklingzeit");
        assertFalse(Shield.raise(new Situation(true, true, false, false, false, true, false)), "Sprung laeuft");
        assertFalse(Shield.raise(new Situation(true, true, false, true, true, true, false)), "Trank fliegt");
        assertFalse(Shield.raise(new Situation(true, true, false, true, false, false, false)), "kein Pfeil");
    }
}
