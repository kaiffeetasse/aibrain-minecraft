package gg.kai.body.decide;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

/** B4.2: Wo muss ein Setzling hin, und welcher? */
class ForestTest {
    @Test
    void onlyTheLowestLogOnSoil() {
        assertTrue(Forest.stump("birch_log", "grass_block"));
        assertTrue(Forest.stump("oak_log", "dirt"));
        assertFalse(Forest.stump("oak_log", "oak_log"), "Stamm ueber Stamm");
        assertFalse(Forest.stump("oak_log", "oak_planks"), "Balken in einem Haus");
        assertFalse(Forest.stump("stripped_oak_log", "dirt"), "entrindet, das hat jemand verbaut");
        assertFalse(Forest.stump("crimson_stem", "crimson_nylium"), "Pilze im Nether");
    }

    @Test
    void theRightSapling() {
        assertEquals("birch_sapling", Forest.sapling("birch_log"));
        assertEquals("mangrove_propagule", Forest.sapling("mangrove_log"));
        assertNull(Forest.sapling("stone"));
    }

    @Test
    void saplingsComeFromTheirOwnLeaves() {
        assertEquals("birch_leaves", Forest.leaves("birch_sapling"));
        assertEquals("mangrove_leaves", Forest.leaves("mangrove_propagule"));
        assertNull(Forest.leaves("stone"));
    }
}
