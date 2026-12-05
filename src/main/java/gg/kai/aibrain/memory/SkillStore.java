package gg.kai.aibrain.memory;

import com.google.gson.Gson;
import com.google.gson.GsonBuilder;
import com.google.gson.JsonArray;
import com.google.gson.JsonObject;
import com.google.gson.JsonParser;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Locale;

import gg.kai.aibrain.AIBrainMod;
import gg.kai.aibrain.config.AIBrainConfig;

/**
 * Persistent, human-readable skill library. The agent writes what worked and
 * what failed; the next task with overlapping words gets those skills injected
 * into its prompt. Self-improvement without self-modifying code.
 */
public final class SkillStore {
	private static final Gson GSON = new GsonBuilder().setPrettyPrinting().create();

	private SkillStore() {
	}

	private static Path directory() {
		return AIBrainConfig.getDataDirectory().resolve("skills");
	}

	public static void save(String name, String whenToUse, List<String> steps, String notes, boolean success) {
		try {
			Path directory = directory();
			Files.createDirectories(directory);
			String file = name.toLowerCase(Locale.ROOT).replaceAll("[^a-z0-9_-]", "_") + ".json";
			Path path = directory.resolve(file);
			JsonObject json = new JsonObject();
			json.addProperty("name", name);
			json.addProperty("when_to_use", whenToUse);
			JsonArray stepArray = new JsonArray();
			steps.forEach(stepArray::add);
			json.add("steps", stepArray);
			json.addProperty("notes", notes == null ? "" : notes);
			json.addProperty("success", success ? 1 : 0);
			json.addProperty("failures", success ? 0 : 1);
			json.addProperty("updated", System.currentTimeMillis());
			Files.writeString(path, GSON.toJson(json), StandardCharsets.UTF_8);
		} catch (IOException exception) {
			AIBrainMod.LOGGER.error("Could not save skill {}", name, exception);
		}
	}

	public static List<JsonObject> all() {
		List<JsonObject> skills = new ArrayList<>();
		Path directory = directory();
		if (!Files.isDirectory(directory)) {
			return skills;
		}
		try (var stream = Files.list(directory)) {
			stream.filter(path -> path.toString().endsWith(".json")).forEach(path -> {
				try {
					JsonObject json = JsonParser.parseString(Files.readString(path)).getAsJsonObject();
					skills.add(json);
				} catch (Exception exception) {
					AIBrainMod.LOGGER.warn("Skipping unreadable skill {}", path);
				}
			});
		} catch (IOException exception) {
			AIBrainMod.LOGGER.warn("Could not list skills", exception);
		}
		return skills;
	}

	public static List<JsonObject> search(String query, int limit) {
		List<JsonObject> all = all();
		if (query == null || query.isBlank()) {
			return all.stream().limit(limit).toList();
		}
		String[] tokens = query.toLowerCase(Locale.ROOT).split("[^a-z0-9_]+");
		return all.stream()
			.map(skill -> new Object[]{skill, score(skill, tokens)})
			.filter(pair -> (double) pair[1] > 0.0)
			.sorted(Comparator.comparingDouble(pair -> -(double) pair[1]))
			.limit(limit)
			.map(pair -> (JsonObject) pair[0])
			.toList();
	}

	private static double score(JsonObject skill, String[] tokens) {
		String haystack = (skill.has("name") ? skill.get("name").getAsString() : "") + " "
			+ (skill.has("when_to_use") ? skill.get("when_to_use").getAsString() : "") + " "
			+ (skill.has("steps") ? skill.get("steps").toString() : "");
		String lower = haystack.toLowerCase(Locale.ROOT);
		double hits = 0;
		for (String token : tokens) {
			if (token.length() > 2 && lower.contains(token)) {
				hits += 1;
			}
		}
		int success = skill.has("success") ? skill.get("success").getAsInt() : 0;
		return hits + Math.min(2, success * 0.1);
	}

	/** Compact block injected into the system prompt for a new task. */
	public static String promptBlock(String task) {
		List<JsonObject> relevant = search(task, 3);
		if (relevant.isEmpty()) {
			return "";
		}
		StringBuilder builder = new StringBuilder("\nLEARNED SKILLS (from earlier tasks, use if relevant):\n");
		for (JsonObject skill : relevant) {
			builder.append("- ").append(skill.get("name").getAsString()).append(": ");
			if (skill.has("when_to_use")) {
				builder.append(skill.get("when_to_use").getAsString()).append(". ");
			}
			if (skill.has("steps")) {
				builder.append("steps: ").append(skill.get("steps").toString()).append(' ');
			}
			if (skill.has("notes") && !skill.get("notes").getAsString().isBlank()) {
				builder.append("notes: ").append(skill.get("notes").getAsString());
			}
			builder.append('\n');
		}
		return builder.toString();
	}
}
