package gg.kai.aibrain.skill;

import java.util.Map;
import java.util.Optional;

/**
 * Item id -> where it comes from in the world (TOK-2 step 4): a block that drops
 * it, a mob that drops it, or a log tag handled by {@code gather_wood}.
 *
 * <p>This replaces the fixed table inside {@code EnsureItemTask}; it is the offline
 * half of the item catalogue. The planner may only gather items listed here,
 * everything else has to come from a recipe (or is honestly "no source").</p>
 */
public final class SourceCatalog {
	private record Source(String block, String mob) {
	}

	private static final Map<String, Source> SOURCES = Map.ofEntries(
		Map.entry("minecraft:cobblestone", new Source("minecraft:stone", null)),
		Map.entry("minecraft:cobbled_deepslate", new Source("minecraft:deepslate", null)),
		Map.entry("minecraft:stone", new Source("minecraft:stone", null)),
		Map.entry("minecraft:sand", new Source("minecraft:sand", null)),
		Map.entry("minecraft:red_sand", new Source("minecraft:red_sand", null)),
		Map.entry("minecraft:gravel", new Source("minecraft:gravel", null)),
		Map.entry("minecraft:dirt", new Source("minecraft:grass_block", null)),
		Map.entry("minecraft:clay_ball", new Source("minecraft:clay", null)),
		Map.entry("minecraft:coal", new Source("minecraft:coal_ore", null)),
		Map.entry("minecraft:raw_iron", new Source("minecraft:iron_ore", null)),
		Map.entry("minecraft:raw_copper", new Source("minecraft:copper_ore", null)),
		Map.entry("minecraft:raw_gold", new Source("minecraft:gold_ore", null)),
		Map.entry("minecraft:diamond", new Source("minecraft:diamond_ore", null)),
		Map.entry("minecraft:emerald", new Source("minecraft:emerald_ore", null)),
		Map.entry("minecraft:lapis_lazuli", new Source("minecraft:lapis_ore", null)),
		Map.entry("minecraft:redstone", new Source("minecraft:redstone_ore", null)),
		Map.entry("minecraft:quartz", new Source("minecraft:nether_quartz_ore", null)),
		Map.entry("minecraft:bone", new Source(null, "minecraft:skeleton")),
		Map.entry("minecraft:string", new Source(null, "minecraft:spider")),
		Map.entry("minecraft:spider_eye", new Source(null, "minecraft:spider")),
		Map.entry("minecraft:rotten_flesh", new Source(null, "minecraft:zombie")),
		Map.entry("minecraft:gunpowder", new Source(null, "minecraft:creeper")));

	/** Items gathered by felling whole trees, not by single-block mining. */
	private static final java.util.Set<String> LOG_ITEMS = java.util.Set.of(
		"minecraft:oak_log", "minecraft:birch_log", "minecraft:spruce_log", "minecraft:jungle_log",
		"minecraft:acacia_log", "minecraft:dark_oak_log", "minecraft:mangrove_log", "minecraft:cherry_log",
		"minecraft:pale_oak_log", "minecraft:crimson_stem", "minecraft:warped_stem");

	private SourceCatalog() {
	}

	public static Optional<String> blockFor(String itemId) {
		Source source = SOURCES.get(normalize(itemId));
		return source == null || source.block() == null ? Optional.empty() : Optional.of(source.block());
	}

	public static Optional<String> mobFor(String itemId) {
		Source source = SOURCES.get(normalize(itemId));
		return source == null || source.mob() == null ? Optional.empty() : Optional.of(source.mob());
	}

	public static boolean isLog(String itemId) {
		return LOG_ITEMS.contains(normalize(itemId));
	}

	public static boolean hasSource(String itemId) {
		return blockFor(itemId).isPresent() || mobFor(itemId).isPresent() || isLog(itemId);
	}

	private static String normalize(String id) {
		return id.contains(":") ? id : "minecraft:" + id;
	}
}
