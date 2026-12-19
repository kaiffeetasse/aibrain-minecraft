package gg.kai.body.decide;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

/** B20.1: Freigabe pruefen. Wer hat die Truhe hingestellt, und wofuer will er sie oeffnen? */
class ChestsTest {
    @Test
    @DisplayName("eigene und freigegebene Truhen darf er immer oeffnen")
    void ownOrReleased() {
        assertTrue(Chests.mayOpen(true, false, false, false, false)); // selbst gesetzt
        assertTrue(Chests.mayOpen(false, true, false, false, false)); // freigegeben
        assertTrue(Chests.mayOpen(false, true, true, true, false)); // freigegeben, auch im Haus und im Schutzgebiet
    }

    @Test
    @DisplayName("eine fremde Truhe bleibt zu, wenn ein Spieler etwas daraus haben will: erst fragen")
    void askFirst() {
        assertFalse(Chests.mayOpen(false, false, false, false, false)); // allein auf der Wiese
        assertFalse(Chests.mayOpen(false, false, false, true, false)); // in einem Haus
    }

    @Test
    @DisplayName("Pluendern nur, wo kein Mensch gebaut hat")
    void loot() {
        assertTrue(Chests.mayOpen(false, false, false, false, true)); // Wuestentempel, Portalruine
        assertFalse(Chests.mayOpen(false, false, false, true, true)); // Truhe im Haus
        assertFalse(Chests.mayOpen(false, false, true, false, true)); // Schutzgebiet
    }

    @Test
    @DisplayName("B20.3: eine Truhe in der Naehe nehmen, fuer eine weit weg nicht loslaufen")
    void nearEnough() {
        assertTrue(Chests.worthWalking(3, 0, -4));
        assertTrue(Chests.worthWalking(Chests.WALK, 0, 0));
        assertFalse(Chests.worthWalking(Chests.WALK + 1, 0, 0));
        assertFalse(Chests.worthWalking(30, 30, 30)); // schraeg sind das 52 Bloecke
    }
}
