package gg.kai.body.decide;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

class MobsTest {
    @Test
    void onlyKnownWildMobsAreAccepted() {
        assertTrue(Mobs.allowed("cow"));
        assertTrue(Mobs.allowed("zombie"));
        assertFalse(Mobs.allowed("player"));
        assertFalse(Mobs.allowed("armor_stand"));
        assertFalse(Mobs.allowed(null));
    }

    @Test
    void wildLivingMobMayBeAttacked() {
        assertTrue(Mobs.mayAttack(false, false, false, true));
    }

    @Test
    void neverPlayersTamedNamedOrDead() {
        assertFalse(Mobs.mayAttack(true, false, false, true));
        assertFalse(Mobs.mayAttack(false, true, false, true));
        assertFalse(Mobs.mayAttack(false, false, true, true));
        assertFalse(Mobs.mayAttack(false, false, false, false));
        assertFalse(Mobs.mayAttack(true, true, true, false));
    }
}
