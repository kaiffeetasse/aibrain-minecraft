package gg.kai.aibrain.skill;

import java.util.Map;

/**
 * Block id -> the item a plain (no silk touch, no fortune) break drops (TOK-2 step 3).
 *
 * <p>Offline and deliberately small: it covers the surface blocks the skills use.
 * The live world decides which blocks exist; this table only tells the task which
 * inventory count to watch, so "10 stone" is measured as "10 cobblestone".</p>
 */
public final class DropTable {
	private static final Map<String, String> DROPS = Map.ofEntries(
		Map.entry("minecraft:stone", "minecraft:cobblestone"),
		Map.entry("minecraft:deepslate", "minecraft:cobbled_deepslate"),
		Map.entry("minecraft:grass_block", "minecraft:dirt"),
		Map.entry("minecraft:mycelium", "minecraft:dirt"),
		Map.entry("minecraft:podzol", "minecraft:dirt"),
		Map.entry("minecraft:coarse_dirt", "minecraft:dirt"),
		Map.entry("minecraft:rooted_dirt", "minecraft:dirt"),
		Map.entry("minecraft:coal_ore", "minecraft:coal"),
		Map.entry("minecraft:deepslate_coal_ore", "minecraft:coal"),
		Map.entry("minecraft:iron_ore", "minecraft:raw_iron"),
		Map.entry("minecraft:deepslate_iron_ore", "minecraft:raw_iron"),
		Map.entry("minecraft:copper_ore", "minecraft:raw_copper"),
		Map.entry("minecraft:deepslate_copper_ore", "minecraft:raw_copper"),
		Map.entry("minecraft:gold_ore", "minecraft:raw_gold"),
		Map.entry("minecraft:deepslate_gold_ore", "minecraft:raw_gold"),
		Map.entry("minecraft:diamond_ore", "minecraft:diamond"),
		Map.entry("minecraft:deepslate_diamond_ore", "minecraft:diamond"),
		Map.entry("minecraft:emerald_ore", "minecraft:emerald"),
		Map.entry("minecraft:deepslate_emerald_ore", "minecraft:emerald"),
		Map.entry("minecraft:lapis_ore", "minecraft:lapis_lazuli"),
		Map.entry("minecraft:deepslate_lapis_ore", "minecraft:lapis_lazuli"),
		Map.entry("minecraft:redstone_ore", "minecraft:redstone"),
		Map.entry("minecraft:deepslate_redstone_ore", "minecraft:redstone"),
		Map.entry("minecraft:nether_quartz_ore", "minecraft:quartz"),
		Map.entry("minecraft:nether_gold_ore", "minecraft:gold_nugget"));

	private DropTable() {
	}

	/** The item the block drops; identity for blocks that drop themselves. */
	public static String dropFor(String blockId) {
		String id = blockId.contains(":") ? blockId : "minecraft:" + blockId;
		return DROPS.getOrDefault(id, id);
	}
}
