package gg.kai.body.decide;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

/** U8.1: Mindestvorrat an Essen je Etappe. */
class ProvisionsTest {
    @Test
    @DisplayName("im End braucht er mindestens 32 gebratene Stuecke")
    void endNeedsTheMost() {
        assertTrue(Provisions.need("the_end") >= 32);
        assertTrue(Provisions.need("the_end") > Provisions.need("the_nether"));
        assertTrue(Provisions.need("the_nether") > Provisions.need("overworld"));
    }

    @Test
    @DisplayName("ueberall gilt mindestens 8, unbekannte Dimension wie Oberwelt")
    void atLeastEight() {
        assertEquals(8, Provisions.need("overworld"));
        assertEquals(8, Provisions.need("unknown"));
        assertEquals(8, Provisions.need(null));
    }
}
