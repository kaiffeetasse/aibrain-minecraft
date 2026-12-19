package gg.kai.body.decide;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

class GearTest {
    @Test
    void armorPiecesByName() {
        assertEquals("helmet", Gear.piece("iron_helmet"));
        assertEquals("helmet", Gear.piece("turtle_helmet"));
        assertEquals("chestplate", Gear.piece("diamond_chestplate"));
        assertEquals("leggings", Gear.piece("leather_leggings"));
        assertEquals("boots", Gear.piece("golden_boots"));
        assertEquals("", Gear.piece("iron_sword"));
        assertTrue(Gear.isArmor("netherite_boots"));
        assertFalse(Gear.isArmor("bread"));
    }

    @Test
    void validTakeOffPieces() {
        assertTrue(Gear.validPiece("helmet"));
        assertTrue(Gear.validPiece("chestplate"));
        assertFalse(Gear.validPiece("sword"));
        assertFalse(Gear.validPiece(null));
    }
}
