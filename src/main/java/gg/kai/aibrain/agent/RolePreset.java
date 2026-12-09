package gg.kai.aibrain.agent;

import com.google.gson.JsonArray;
import com.google.gson.JsonElement;
import com.google.gson.JsonObject;
import com.google.gson.JsonParser;

import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.stream.Stream;

import gg.kai.aibrain.AIBrainMod;
import gg.kai.aibrain.config.AIBrainConfig;

/**
 * BIZ-2: a specialist role is a JSON preset that registers fewer tools, ships
 * its own system prompt, own capability mask and own price tier. The point is
 * a shorter prompt and fewer wrong grabs — not a runtime "you may not" check.
 *
 * Lookup order: {@code <config>/aibrain/roles/<id>.json} wins over the preset
 * bundled in the jar ({@code /roles/<id>.json}). That is AC5: a role can be
 * edited on a running server (add a tool, change limits) and reloaded without
 * a code change.
 */
public record RolePreset(
		String id,
		String displayName,
		String icon,
		String priceTier,
		String prompt,
		List<String> tools,
		List<String> skills,
		List<String> can,
		List<String> cannot,
		int maxSteps) {

	/** No role filter: the all-rounder sees every registered tool. */
	public static final String ALLROUNDER = "allrounder";

	/** The eight specialist professions of BIZ-2; files in {@code config/aibrain/roles/}. */
	private static final String[] BUNDLED = {
		"lumberjack", "miner", "prospector", "builder",
		"alchemist", "farmer", "guard", "angler"
	};

	/** Where an operator drops edited presets. Missing directory is fine. */
	private static Path directory() {
		return AIBrainConfig.getDataDirectory().resolve("roles");
	}

	public static List<String> ids() {
		Set<String> ids = new LinkedHashSet<>(List.of(BUNDLED));
		try {
			Path directory = directory();
			if (Files.isDirectory(directory)) {
				try (Stream<Path> files = Files.list(directory)) {
					files.map(path -> path.getFileName().toString())
						.filter(name -> name.endsWith(".json"))
						.map(name -> name.substring(0, name.length() - ".json".length()))
						.filter(name -> name.matches("[a-z0-9_-]{2,32}"))
						.forEach(ids::add);
				}
			}
		} catch (Exception exception) {
			// Fabric is absent in unit tests; the bundled presets stay usable.
			AIBrainMod.LOGGER.debug("role directory not readable: {}", exception.toString());
		}
		return new ArrayList<>(ids);
	}

	public static List<RolePreset> all() {
		List<RolePreset> presets = new ArrayList<>();
		for (String id : ids()) {
			RolePreset preset = load(id);
			if (preset != null) {
				presets.add(preset);
			}
		}
		return presets;
	}

	/** @return the preset or {@code null} when the id is unknown/unreadable. */
	public static RolePreset load(String id) {
		if (id == null || id.isBlank()) {
			return null;
		}
		String normalized = id.trim().toLowerCase(java.util.Locale.ROOT);
		if (ALLROUNDER.equals(normalized)) {
			return null;
		}
		try {
			Path file = directory().resolve(normalized + ".json");
			if (Files.isRegularFile(file)) {
				return parse(normalized, Files.readString(file, StandardCharsets.UTF_8));
			}
		} catch (Exception exception) {
			AIBrainMod.LOGGER.debug("role override not readable: {}", exception.toString());
		}
		try (InputStream stream = RolePreset.class.getResourceAsStream("/roles/" + normalized + ".json")) {
			if (stream != null) {
				return parse(normalized,
					new String(stream.readAllBytes(), StandardCharsets.UTF_8));
			}
		} catch (Exception exception) {
			AIBrainMod.LOGGER.warn("bundled role {} unreadable: {}", normalized, exception.toString());
		}
		return null;
	}

	/** Visible for tests: parse without touching the config directory. */
	public static RolePreset parse(String id, String json) {
		JsonObject root;
		try {
			root = JsonParser.parseString(json).getAsJsonObject();
		} catch (Exception exception) {
			throw new IllegalArgumentException("role " + id + ": invalid JSON (" + exception.getMessage() + ")", exception);
		}
		JsonArray tools = root.has("tools") ? root.getAsJsonArray("tools") : new JsonArray();
		if (tools.isEmpty()) {
			throw new IllegalArgumentException("role " + id + ": tools[] is empty — a role without tools is useless");
		}
		int maxSteps = 0;
		if (root.has("limits") && root.getAsJsonObject("limits").has("maxSteps")) {
			maxSteps = root.getAsJsonObject("limits").get("maxSteps").getAsInt();
		}
		JsonArray capabilities = new JsonArray();
		if (root.has("capabilities") && root.getAsJsonObject("capabilities").has("can")) {
			capabilities = root.getAsJsonObject("capabilities").getAsJsonArray("can");
		}
		JsonArray cannot = new JsonArray();
		if (root.has("capabilities") && root.getAsJsonObject("capabilities").has("cannot")) {
			cannot = root.getAsJsonObject("capabilities").getAsJsonArray("cannot");
		}
		return new RolePreset(
			root.has("id") ? root.get("id").getAsString() : id,
			root.has("displayName") ? root.get("displayName").getAsString() : id,
			root.has("icon") ? root.get("icon").getAsString() : "",
			root.has("priceTier") ? root.get("priceTier").getAsString() : "specialist",
			root.has("prompt") ? root.get("prompt").getAsString() : "",
			toStrings(tools),
			toStrings(root.has("skills") ? root.getAsJsonArray("skills") : new JsonArray()),
			toStrings(capabilities),
			toStrings(cannot),
			maxSteps);
	}

	private static List<String> toStrings(JsonArray array) {
		List<String> values = new ArrayList<>();
		for (JsonElement element : array) {
			values.add(element.getAsString());
		}
		return List.copyOf(values);
	}

	/** JSON shape shared with the web console ({@code /api/roles}). */
	public JsonObject toJson() {
		JsonObject json = new JsonObject();
		json.addProperty("id", id);
		json.addProperty("displayName", displayName);
		json.addProperty("icon", icon);
		json.addProperty("priceTier", priceTier);
		JsonArray toolArray = new JsonArray();
		tools.forEach(toolArray::add);
		json.add("tools", toolArray);
		JsonArray skillArray = new JsonArray();
		skills.forEach(skillArray::add);
		json.add("skills", skillArray);
		JsonObject capabilities = new JsonObject();
		JsonArray canArray = new JsonArray();
		can.forEach(canArray::add);
		capabilities.add("can", canArray);
		JsonArray cannotArray = new JsonArray();
		cannot.forEach(cannotArray::add);
		capabilities.add("cannot", cannotArray);
		json.add("capabilities", capabilities);
		JsonObject limits = new JsonObject();
		limits.addProperty("maxSteps", maxSteps);
		json.add("limits", limits);
		return json;
	}

	/** One line for {@code /aibrain role list}. */
	public String summary() {
		return id + " (" + displayName + ", " + priceTier + ", " + tools.size() + " tools)";
	}

	/** Deterministic map for tests and the command; keys are role ids. */
	public static Map<String, RolePreset> byId() {
		Map<String, RolePreset> map = new LinkedHashMap<>();
		for (RolePreset preset : all()) {
			map.put(preset.id, preset);
		}
		return map;
	}

	static String readBundled(String id) {
		try (InputStream stream = RolePreset.class.getResourceAsStream("/roles/" + id + ".json")) {
			return stream == null ? null : new String(stream.readAllBytes(), StandardCharsets.UTF_8);
		} catch (Exception exception) {
			return null;
		}
	}
}
