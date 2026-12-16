package gg.kai.body.decide;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

/** U2.3, Stillstand in Lauf 6: ohne Schild und mit 6 Leben wich der Bot minutenlang Pfeilen aus, die es nicht gab. */
class WoundedTest {
    @Test
    @DisplayName("weicht verletzt und ohne Schild einem Pfeil aus")
    void dodgesArrow() {
        assertTrue(Wounded.dodge(10, false, true));
    }

    @Test
    @DisplayName("weicht nicht aus, wenn kein Pfeil kommt")
    void nothingToDodge() {
        assertFalse(Wounded.dodge(6, false, false));
    }

    @Test
    @DisplayName("weicht nicht aus, solange er gesund ist oder einen Schild hat")
    void healthyOrShielded() {
        assertFalse(Wounded.dodge(10.5f, false, true), "gesund");
        assertFalse(Wounded.dodge(6, true, true), "Schild");
    }

    @Test
    @DisplayName("flieht verletzt vor einem Gegner in Sicht")
    void fleesFromEnemy() {
        assertTrue(Wounded.flee(10, true));
        assertFalse(Wounded.flee(10.5f, true), "gesund");
    }

    @Test
    @DisplayName("flieht nicht, wenn kein Gegner in Sicht ist")
    void nothingToFleeFrom() {
        assertFalse(Wounded.flee(6, false));
    }
}
