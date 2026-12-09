package gg.kai.aibrain.guard;

import com.google.gson.JsonArray;
import com.google.gson.JsonElement;
import com.google.gson.JsonObject;
import com.google.gson.JsonParser;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;

/**
 * QA-2: the destructive-action guard is configuration, not code. One JSON
 * document holds the mode, the global lists, optional per-world and per-bot
 * overrides and the protected regions.
 *
 * <p>Everything here is pure: no Fabric, no file system, so the unit tests can
 * evaluate the full matrix (mode × list) without a server.
 */
public record GuardConfig(
		String mode,
		Set<String> blacklist,
		Set<String> whitelist,
		Set<String> protectedBlocks,
		List<Region> regions,
		Map<String, Override> perWorld,
		Map<String, Override> perBot,
		boolean panic) {

	public static final String OFF = "off";
	public static final String WARN = "warn";
	public static final String BLOCK = "block";
	public static final String DRY_RUN = "dry-run";
	public static final List<String> MODES = List.of(OFF, WARN, BLOCK, DRY_RUN);

	/** A cuboid the bot must not touch (someone else's base). */
	public record Region(String name, String world, int[] from, int[] to) {
		public boolean contains(String dimension, int x, int y, int z) {
			if (world != null && !world.isBlank() && !world.equals(dimension)) {
				return false;
			}
			return x >= Math.min(from[0], to[0]) && x <= Math.max(from[0], to[0])
					&& y >= Math.min(from[1], to[1]) && y <= Math.max(from[1], to[1])
					&& z >= Math.min(from[2], to[2]) && z <= Math.max(from[2], to[2]);
		}
	}

	/** A per-world or per-bot layer; every field may be null meaning "inherit". */
	public record Override(String mode, Set<String> blacklist, Set<String> whitelist) {
	}

	/**
	 * Conservative defaults: the bot may not handle the classic griefing blocks.
	 * Containers and workstations are break-protected because they are usually
	 * someone's build; a server owner whitelists its own chests if it wants.
	 */
	public static GuardConfig defaults() {
		return new GuardConfig(
				BLOCK,
				Set.of("minecraft:lava", "minecraft:fire", "minecraft:soul_fire", "minecraft:tnt",
						"minecraft:command_block", "minecraft:chain_command_block",
						"minecraft:repeating_command_block", "minecraft:barrier", "minecraft:spawner",
						"minecraft:structure_block", "minecraft:structure_void", "minecraft:bedrock",
						"minecraft:respawn_anchor", "minecraft:end_portal_frame", "minecraft:jigsaw",
						"minecraft:flint_and_steel", "minecraft:lava_bucket", "minecraft:water_bucket"),
				Set.of(),
				Set.of("minecraft:chest", "minecraft:trapped_chest", "minecraft:barrel",
						"minecraft:furnace", "minecraft:blast_furnace", "minecraft:smoker",
						"minecraft:brewing_stand", "minecraft:beacon", "minecraft:lectern",
						"minecraft:enchanting_table", "minecraft:anvil", "minecraft:bell",
						"minecraft:*_bed", "minecraft:*_shulker_box"),
				List.of(),
				Map.of(),
				Map.of(),
				false);
	}

	/** Parses one document; throws with a readable message on bad input. */
	public static GuardConfig parse(String json) {
		JsonObject root;
		try {
			root = JsonParser.parseString(json).getAsJsonObject();
		} catch (Exception exception) {
			throw new IllegalArgumentException("guard.json: invalid JSON (" + exception.getMessage() + ")", exception);
		}
		String mode = root.has("mode") ? normalizeMode(root.get("mode").getAsString()) : BLOCK;
		Set<String> blacklist = ids(root, "blacklist", defaults().blacklist());
		Set<String> whitelist = ids(root, "whitelist", Set.of());
		Set<String> protectedBlocks = ids(root, "protected_blocks", defaults().protectedBlocks());
		List<Region> regions = new ArrayList<>();
		if (root.has("regions")) {
			for (JsonElement element : root.getAsJsonArray("regions")) {
				JsonObject region = element.getAsJsonObject();
				regions.add(new Region(
						region.has("name") ? region.get("name").getAsString() : "region" + regions.size(),
						region.has("world") ? region.get("world").getAsString() : "",
						coordinates(region.getAsJsonArray("from")),
						coordinates(region.getAsJsonArray("to"))));
			}
		}
		return new GuardConfig(mode, blacklist, whitelist, protectedBlocks, List.copyOf(regions),
				overrides(root, "per_world"), overrides(root, "per_bot"),
				root.has("panic") && root.get("panic").getAsBoolean());
	}

	public JsonObject toJson() {
		JsonObject root = new JsonObject();
		root.addProperty("mode", mode);
		root.add("blacklist", array(blacklist));
		root.add("whitelist", array(whitelist));
		root.add("protected_blocks", array(protectedBlocks));
		JsonArray regionArray = new JsonArray();
		for (Region region : regions) {
			JsonObject entry = new JsonObject();
			entry.addProperty("name", region.name());
			entry.addProperty("world", region.world());
			entry.add("from", coordinates(region.from()));
			entry.add("to", coordinates(region.to()));
			regionArray.add(entry);
		}
		if (!regionArray.isEmpty()) {
			root.add("regions", regionArray);
		}
		JsonObject world = new JsonObject();
		perWorld.forEach((key, layer) -> world.add(key, layerToJson(layer)));
		if (!world.isEmpty()) {
			root.add("per_world", world);
		}
		JsonObject bot = new JsonObject();
		perBot.forEach((key, layer) -> bot.add(key, layerToJson(layer)));
		if (!bot.isEmpty()) {
			root.add("per_bot", bot);
		}
		root.addProperty("panic", panic);
		return root;
	}

	// --- effective settings -------------------------------------------------

	public String modeFor(String bot, String dimension) {
		Override perBotLayer = perBot.get(bot);
		if (perBotLayer != null && perBotLayer.mode() != null) {
			return perBotLayer.mode();
		}
		Override perWorldLayer = perWorld.get(dimension);
		if (perWorldLayer != null && perWorldLayer.mode() != null) {
			return perWorldLayer.mode();
		}
		return mode;
	}

	public Set<String> blacklistFor(String bot, String dimension) {
		Set<String> merged = new LinkedHashSet<>(blacklist);
		Override world = perWorld.get(dimension);
		if (world != null && world.blacklist() != null) {
			merged.addAll(world.blacklist());
		}
		Override person = perBot.get(bot);
		if (person != null && person.blacklist() != null) {
			merged.addAll(person.blacklist());
		}
		return merged;
	}

	public Set<String> whitelistFor(String bot, String dimension) {
		Set<String> merged = new LinkedHashSet<>(whitelist);
		Override world = perWorld.get(dimension);
		if (world != null && world.whitelist() != null) {
			merged.addAll(world.whitelist());
		}
		Override person = perBot.get(bot);
		if (person != null && person.whitelist() != null) {
			merged.addAll(person.whitelist());
		}
		return merged;
	}

	public Region regionAt(String dimension, int x, int y, int z) {
		for (Region region : regions) {
			if (region.contains(dimension, x, y, z)) {
				return region;
			}
		}
		return null;
	}

	/** `minecraft:*_bed` matches every bed; a bare id matches exactly. */
	public static boolean matches(Set<String> patterns, String id) {
		if (id == null || id.isBlank()) {
			return false;
		}
		String wanted = normalizeId(id);
		for (String pattern : patterns) {
			String normalized = normalizeId(pattern);
			if (!normalized.contains("*")) {
				if (normalized.equals(wanted)) {
					return true;
				}
				continue;
			}
			String regex = normalized.replace(".", "\\.").replace("*", ".*");
			if (wanted.matches(regex)) {
				return true;
			}
		}
		return false;
	}

	public static String normalizeId(String id) {
		String trimmed = id.trim().toLowerCase(Locale.ROOT);
		return trimmed.contains(":") ? trimmed : "minecraft:" + trimmed;
	}

	public static String normalizeMode(String mode) {
		String normalized = mode == null ? "" : mode.trim().toLowerCase(Locale.ROOT);
		if (!MODES.contains(normalized)) {
			throw new IllegalArgumentException("unknown guard mode '" + mode + "' (allowed: " + String.join(", ", MODES) + ")");
		}
		return normalized;
	}

	private static Set<String> ids(JsonObject root, String key, Set<String> fallback) {
		if (!root.has(key) || !root.get(key).isJsonArray()) {
			return fallback;
		}
		Set<String> values = new LinkedHashSet<>();
		for (JsonElement element : root.getAsJsonArray(key)) {
			values.add(normalizeId(element.getAsString()));
		}
		return values;
	}

	private static Map<String, Override> overrides(JsonObject root, String key) {
		Map<String, Override> map = new LinkedHashMap<>();
		if (!root.has(key) || !root.get(key).isJsonObject()) {
			return map;
		}
		JsonObject block = root.getAsJsonObject(key);
		for (String name : block.keySet()) {
			JsonObject entry = block.getAsJsonObject(name);
			map.put(name, new Override(
					entry.has("mode") ? normalizeMode(entry.get("mode").getAsString()) : null,
					entry.has("blacklist") ? ids(entry, "blacklist", Set.of()) : null,
					entry.has("whitelist") ? ids(entry, "whitelist", Set.of()) : null));
		}
		return map;
	}

	private static JsonObject layerToJson(Override layer) {
		JsonObject entry = new JsonObject();
		if (layer.mode() != null) {
			entry.addProperty("mode", layer.mode());
		}
		if (layer.blacklist() != null) {
			entry.add("blacklist", array(layer.blacklist()));
		}
		if (layer.whitelist() != null) {
			entry.add("whitelist", array(layer.whitelist()));
		}
		return entry;
	}

	private static JsonArray array(Set<String> values) {
		JsonArray array = new JsonArray();
		values.forEach(array::add);
		return array;
	}

	private static JsonArray coordinates(int[] values) {
		JsonArray array = new JsonArray();
		for (int value : values) {
			array.add(value);
		}
		return array;
	}

	private static int[] coordinates(JsonArray array) {
		if (array == null || array.size() != 3) {
			throw new IllegalArgumentException("guard region needs from/to with three coordinates");
		}
		return new int[] { array.get(0).getAsInt(), array.get(1).getAsInt(), array.get(2).getAsInt() };
	}
}
