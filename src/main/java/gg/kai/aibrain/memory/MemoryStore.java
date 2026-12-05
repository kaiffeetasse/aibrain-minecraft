package gg.kai.aibrain.memory;

import com.google.gson.Gson;
import com.google.gson.GsonBuilder;
import com.google.gson.JsonObject;
import com.google.gson.JsonParser;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;

import gg.kai.aibrain.AIBrainMod;
import gg.kai.aibrain.config.AIBrainConfig;

/** Small persistent key/value memory for facts the agent wants to keep. */
public final class MemoryStore {
	private static final Gson GSON = new GsonBuilder().setPrettyPrinting().create();
	private static final int MAX_ENTRIES = 200;

	private MemoryStore() {
	}

	private static Path file() {
		return AIBrainConfig.getDataDirectory().resolve("memory.json");
	}

	private static JsonObject load() {
		Path path = file();
		if (!Files.exists(path)) {
			return new JsonObject();
		}
		try {
			JsonObject json = JsonParser.parseString(Files.readString(path, StandardCharsets.UTF_8)).getAsJsonObject();
			return json == null ? new JsonObject() : json;
		} catch (Exception exception) {
			AIBrainMod.LOGGER.warn("Could not read agent memory", exception);
			return new JsonObject();
		}
	}

	private static void store(JsonObject json) {
		try {
			Files.createDirectories(file().getParent());
			Files.writeString(file(), GSON.toJson(json), StandardCharsets.UTF_8);
		} catch (IOException exception) {
			AIBrainMod.LOGGER.error("Could not write agent memory", exception);
		}
	}

	public static void remember(String key, String value) {
		JsonObject json = load();
		while (json.size() >= MAX_ENTRIES && json.keySet().iterator().hasNext()) {
			json.remove(json.keySet().iterator().next());
		}
		json.addProperty(key, value);
		store(json);
	}

	public static List<String[]> recall(String query, int limit) {
		JsonObject json = load();
		String needle = query == null ? "" : query.toLowerCase(Locale.ROOT);
		List<String[]> matches = new ArrayList<>();
		for (String key : json.keySet()) {
			String value = json.get(key).getAsString();
			if (needle.isBlank() || key.toLowerCase(Locale.ROOT).contains(needle)
				|| value.toLowerCase(Locale.ROOT).contains(needle)) {
				matches.add(new String[]{key, value});
				if (matches.size() >= limit) {
					break;
				}
			}
		}
		return matches;
	}
}
