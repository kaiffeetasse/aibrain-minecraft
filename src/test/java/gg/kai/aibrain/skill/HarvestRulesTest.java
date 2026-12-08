package gg.kai.aibrain.skill;

import org.junit.jupiter.api.Test;

import java.util.Optional;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

/** The offline tool table must match the vanilla tiers (TOK-2 test plan). */
class HarvestRulesTest {
	@Test
	void stoneNeedsAWoodenPickaxe() {
		assertEquals(Optional.of("minecraft:wooden_pickaxe"),
			HarvestRules.minimumPickaxeForId("minecraft:stone"));
	}

	@Test
	void coalOreNeedsAWoodenPickaxe() {
		assertEquals(Optional.of("minecraft:wooden_pickaxe"),
			HarvestRules.minimumPickaxeForId("minecraft:coal_ore"));
	}

	@Test
	void ironOreNeedsAStonePickaxe() {
		assertEquals(Optional.of("minecraft:stone_pickaxe"),
			HarvestRules.minimumPickaxeForId("minecraft:iron_ore"));
	}

	@Test
	void diamondOreNeedsAnIronPickaxe() {
		assertEquals(Optional.of("minecraft:iron_pickaxe"),
			HarvestRules.minimumPickaxeForId("minecraft:diamond_ore"));
	}

	@Test
	void obsidianNeedsADiamondPickaxe() {
		assertEquals(Optional.of("minecraft:diamond_pickaxe"),
			HarvestRules.minimumPickaxeForId("minecraft:obsidian"));
	}

	@Test
	void dirtNeedsNoTool() {
		assertTrue(HarvestRules.minimumPickaxeForId("minecraft:dirt").isEmpty());
	}

	@Test
	void logsAndSandNeedNoTool() {
		assertTrue(HarvestRules.minimumPickaxeForId("minecraft:oak_log").isEmpty());
		assertTrue(HarvestRules.minimumPickaxeForId("minecraft:sand").isEmpty());
	}

	@Test
	void idsWithoutNamespaceAreNormalized() {
		assertEquals(Optional.of("minecraft:stone_pickaxe"),
			HarvestRules.minimumPickaxeForId("iron_ore"));
	}
}
