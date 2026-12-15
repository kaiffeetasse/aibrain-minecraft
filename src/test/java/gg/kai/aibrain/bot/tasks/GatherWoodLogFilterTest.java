package gg.kai.aibrain.bot.tasks;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

/**
 * BOT-12 AC4: an order that names a log ("10 spruce") must fell only that log.
 * Before this, the tree search scanned every {@code *_log} and the nearest
 * oak satisfied a spruce order while the inventory counter stayed at zero.
 */
class GatherWoodLogFilterTest {
	@Test
	void exactSpruceMatchesOnlySpruce() {
		assertTrue(GatherWoodTask.logIdMatches("minecraft:spruce_log", "minecraft:spruce_log"));
		assertFalse(GatherWoodTask.logIdMatches("minecraft:spruce_log", "minecraft:oak_log"));
		assertFalse(GatherWoodTask.logIdMatches("minecraft:spruce_log", "minecraft:spruce_leaves"));
	}

	@Test
	void noExactLogMatchesTheWholeFamily() {
		assertTrue(GatherWoodTask.logIdMatches(null, "minecraft:oak_log"));
		assertTrue(GatherWoodTask.logIdMatches(null, "minecraft:birch_wood"));
		assertFalse(GatherWoodTask.logIdMatches(null, "minecraft:stone"));
	}

	@Test
	void spruceTravelsToTaigaNotAnyForest() {
		assertEquals("is_taiga", GatherWoodTask.biomeTagNameFor("minecraft:spruce_log"));
		assertEquals("is_jungle", GatherWoodTask.biomeTagNameFor("minecraft:jungle_log"));
		assertEquals("is_forest", GatherWoodTask.biomeTagNameFor("minecraft:oak_log"));
		assertEquals("is_forest", GatherWoodTask.biomeTagNameFor(null));
	}
}
