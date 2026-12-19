package gg.kai.body.decide;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

/** U2.1: wann zieht er sich zurueck — nach Leben, Gegnern und Essen. */
class RetreatTest {
    @Test
    @DisplayName("ohne Gegner oder gesund: kein Rueckzug")
    void noNeedToRetreat() {
        assertFalse(Retreat.now(4f, 0, false), "kein Gegner");
        assertFalse(Retreat.now(10.5f, 3, false), "gesund");
    }

    @Test
    @DisplayName("drei Herzen oder weniger: immer zurueck, auch mit Essen")
    void criticalAlwaysRetreats() {
        assertTrue(Retreat.now(6f, 1, true));
        assertTrue(Retreat.now(4f, 1, true));
    }

    @Test
    @DisplayName("verletzt ohne Essen: zurueck, weil er sich nicht heilen kann")
    void noFoodMeansRetreat() {
        assertTrue(Retreat.now(8.5f, 1, false));
    }

    @Test
    @DisplayName("verletzt mit Essen: bleibt bei einem Gegner, weicht bei Uebermacht")
    void foodDecidesWithOneEnemy() {
        assertFalse(Retreat.now(8.5f, 1, true), "einer, mit Essen");
        assertTrue(Retreat.now(8.5f, 2, true), "zwei Gegner");
    }
}
