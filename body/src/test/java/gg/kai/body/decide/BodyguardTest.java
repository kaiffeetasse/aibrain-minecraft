package gg.kai.body.decide;

import org.junit.jupiter.api.Test;

import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

class BodyguardTest {
    private static Bodyguard.Mob mob(int id, boolean hostile, boolean attacking, double toPlayer, double toBot) {
        return new Bodyguard.Mob(id, hostile, attacking, toPlayer, toBot);
    }

    @Test
    void whoAttacksThePlayer() {
        assertTrue(Bodyguard.attacks(mob(1, true, true, 8, 12), false), "Zombie geht auf Kai los");
        assertTrue(Bodyguard.attacks(mob(1, true, false, 2, 6), false), "Monster direkt neben Kai");
        assertTrue(Bodyguard.attacks(mob(1, true, false, 3.5, 6), true), "Kai nimmt Schaden, es steht daneben");
        assertFalse(Bodyguard.attacks(mob(1, false, false, 1, 3), true), "Kuh neben Kai");
        assertFalse(Bodyguard.attacks(mob(1, true, true, 8, 2), false), "geht auf den Bot los, das regelt die Abwehr");
        assertFalse(Bodyguard.attacks(mob(1, true, true, 20, 25), false), "zu weit weg");
        assertFalse(Bodyguard.attacks(mob(1, true, false, 8, 12), true), "Schaden, aber zu weit weg zum Zuschlagen");
    }

    @Test
    void nearestToThePlayerFirst() {
        assertEquals(2, Bodyguard.target(List.of(mob(1, true, true, 6, 9), mob(2, true, true, 1.5, 4),
                mob(3, false, false, 0.5, 2)), false));
        assertEquals(-1, Bodyguard.target(List.of(mob(3, false, false, 0.5, 2)), false));
        assertEquals(-1, Bodyguard.target(List.of(), true));
    }
}
