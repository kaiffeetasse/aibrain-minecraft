package gg.kai.body.decide;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

/** B19.1: Darf dieser Block weg? */
class ProtectTest {
    @Test
    @DisplayName("im Schutzgebiet bleibt alles stehen")
    void protectionArea() {
        assertFalse(Protect.mayBreak(true, false, false, false)); // Erde im Schutzgebiet
        assertFalse(Protect.mayBreak(true, true, false, false)); // Bretter im Schutzgebiet
    }

    @Test
    @DisplayName("was nur Menschen setzen, bleibt stehen")
    void humanBlocks() {
        assertFalse(Protect.mayBreak(false, true, false, false)); // Bretter, Glas, Tueren, Betten, Truhen
    }

    @Test
    @DisplayName("auch in der Naehe von Menschenwerk bleibt der Boden stehen")
    void nearby() {
        assertFalse(Protect.mayBreak(false, false, true, false));
    }

    @Test
    @DisplayName("wildes Holz, Stein und Erde darf weg")
    void wild() {
        assertTrue(Protect.mayBreak(false, false, false, false));
    }

    @Test
    @DisplayName("was der Bot selbst gesetzt hat, darf wieder weg")
    void selfPlaced() {
        assertTrue(Protect.mayBreak(true, true, true, true));
    }
}
