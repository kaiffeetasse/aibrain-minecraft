package gg.kai.body.decide;

import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

/** U3.1: erst wehren, essen oder fliehen? */
class ThreatTest {
    @Test
    @DisplayName("kein Gegner in der Naehe: essen, wenn er will")
    void eatWhenSafe() {
        assertEquals(Threat.Action.EAT, Threat.choose(false, true, 7f, true));
        assertEquals(Threat.Action.NONE, Threat.choose(false, false, 20f, true));
    }

    @Test
    @DisplayName("Gegner nah und Waffe dabei: wehren, auch beim Essen")
    void fightWithWeapon() {
        assertEquals(Threat.Action.FIGHT, Threat.choose(true, true, 12f, true));
        assertEquals(Threat.Action.FIGHT, Threat.choose(true, false, 12f, true));
    }

    @Test
    @DisplayName("wenig Leben oder keine Waffe: fliehen")
    void fleeWhenWeak() {
        assertEquals(Threat.Action.FLEE, Threat.choose(true, true, 6f, true));
        assertEquals(Threat.Action.FLEE, Threat.choose(true, true, 12f, false));
    }
}
