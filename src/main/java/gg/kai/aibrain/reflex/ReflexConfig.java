package gg.kai.aibrain.reflex;

import com.google.gson.JsonArray;
import com.google.gson.JsonElement;
import com.google.gson.JsonObject;

import java.util.ArrayList;
import java.util.List;

/**
 * Tunables of the reflex layer (TOK-3). Immutable value object with defaults
 * from the story; {@link #from(JsonObject)} reads the {@code reflex} block of
 * {@code config/aibrain.json}. No Minecraft classes: unit tests build their own.
 */
public record ReflexConfig(boolean enabled, int scanRadius, int engageRadius, int fleeHealth, int recoverHealth,
						   int eatFood, int maxMelee, double threshold, double hysteresis, int cooldownTicks,
						   List<String> neutral, List<String> neverFight) {

	public static final ReflexConfig DEFAULTS = new ReflexConfig(
		true, 16, 8, 6, 14, 14, 3, 0.5, 0.15, 40,
		List.of("minecraft:enderman", "minecraft:zombified_piglin", "minecraft:piglin"),
		List.of("minecraft:warden", "minecraft:ender_dragon", "minecraft:wither"));

	public ReflexConfig {
		neutral = List.copyOf(neutral);
		neverFight = List.copyOf(neverFight);
	}

	public static ReflexConfig from(JsonObject block) {
		if (block == null) {
			return DEFAULTS;
		}
		return new ReflexConfig(
			bool(block, "enabled", DEFAULTS.enabled),
			integer(block, "scanRadius", DEFAULTS.scanRadius),
			integer(block, "engageRadius", DEFAULTS.engageRadius),
			integer(block, "fleeHealth", DEFAULTS.fleeHealth),
			integer(block, "recoverHealth", DEFAULTS.recoverHealth),
			integer(block, "eatFood", DEFAULTS.eatFood),
			integer(block, "maxMelee", DEFAULTS.maxMelee),
			decimal(block, "threshold", DEFAULTS.threshold),
			decimal(block, "hysteresis", DEFAULTS.hysteresis),
			integer(block, "cooldownTicks", DEFAULTS.cooldownTicks),
			strings(block, "neutral", DEFAULTS.neutral),
			strings(block, "neverFight", DEFAULTS.neverFight));
	}

	/** Default block written into a fresh {@code aibrain.json}. */
	public static JsonObject defaultJson() {
		JsonObject block = new JsonObject();
		block.addProperty("enabled", DEFAULTS.enabled);
		block.addProperty("scanRadius", DEFAULTS.scanRadius);
		block.addProperty("engageRadius", DEFAULTS.engageRadius);
		block.addProperty("fleeHealth", DEFAULTS.fleeHealth);
		block.addProperty("recoverHealth", DEFAULTS.recoverHealth);
		block.addProperty("eatFood", DEFAULTS.eatFood);
		block.addProperty("maxMelee", DEFAULTS.maxMelee);
		block.addProperty("threshold", DEFAULTS.threshold);
		block.addProperty("hysteresis", DEFAULTS.hysteresis);
		block.addProperty("cooldownTicks", DEFAULTS.cooldownTicks);
		JsonArray neutral = new JsonArray();
		DEFAULTS.neutral.forEach(neutral::add);
		block.add("neutral", neutral);
		JsonArray neverFight = new JsonArray();
		DEFAULTS.neverFight.forEach(neverFight::add);
		block.add("neverFight", neverFight);
		return block;
	}

	private static boolean bool(JsonObject block, String key, boolean fallback) {
		return block.has(key) ? block.get(key).getAsBoolean() : fallback;
	}

	private static int integer(JsonObject block, String key, int fallback) {
		return block.has(key) ? block.get(key).getAsInt() : fallback;
	}

	private static double decimal(JsonObject block, String key, double fallback) {
		return block.has(key) ? block.get(key).getAsDouble() : fallback;
	}

	private static List<String> strings(JsonObject block, String key, List<String> fallback) {
		if (!block.has(key) || !block.get(key).isJsonArray()) {
			return fallback;
		}
		List<String> values = new ArrayList<>();
		for (JsonElement element : block.getAsJsonArray(key)) {
			values.add(element.getAsString());
		}
		return values;
	}
}
