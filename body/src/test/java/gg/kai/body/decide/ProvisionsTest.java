package gg.kai.body.decide;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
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

    @Test
    @DisplayName("vor dem Beschuetzen wird nicht erst Essen gesammelt")
    void protectingComesFirst() {
        assertFalse(Provisions.fillUpFirst("protect Kai", 0, 8));
        assertFalse(Provisions.fillUpFirst("protect Kai", 7, 8));
        assertFalse(Provisions.fillUpFirst("food 20", 0, 8));
        assertFalse(Provisions.fillUpFirst("store log 64", 0, 8)); // B20.3
    }

    @Test
    @DisplayName("vor anderen Auftraegen wird der Vorrat aufgefuellt")
    void otherOrdersGetFoodFirst() {
        assertTrue(Provisions.fillUpFirst("get log 5", 0, 8));
        assertTrue(Provisions.fillUpFirst("follow Kai", 7, 8));
        assertFalse(Provisions.fillUpFirst("get log 5", 8, 8));
        assertFalse(Provisions.fillUpFirst("get log 5", 0, 0));
        assertFalse(Provisions.fillUpFirst(null, 0, 8));
    }
}
