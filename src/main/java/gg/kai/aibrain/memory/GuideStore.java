package gg.kai.aibrain.memory;

import com.google.gson.Gson;
import com.google.gson.JsonObject;
import com.google.gson.reflect.TypeToken;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Locale;

import net.fabricmc.loader.api.FabricLoader;

import gg.kai.aibrain.AIBrainMod;

/**
 * Categorized Minecraft guide library on disk. Guides are plain markdown files
 * under config/aibrain/guides, indexed by guides/index.json. The agent searches
 * them by keyword before guessing game mechanics.
 */
public final class GuideStore {
	private static final Gson GSON = new Gson();
	private static List<Guide> guides = List.of();
	private static Path root;
	private static boolean loaded;

	private GuideStore() {
	}

	public record Guide(String id, String title, String category, List<String> keywords, String summary) {
	}

	public static synchronized void load() {
		root = FabricLoader.getInstance().getConfigDir().resolve("aibrain").resolve("guides");
		Path index = root.resolve("index.json");
		if (!Files.isRegularFile(index)) {
			guides = List.of();
			loaded = true;
			AIBrainMod.LOGGER.info("No guide library at {}", index);
			return;
		}
		try {
			String json = Files.readString(index, StandardCharsets.UTF_8);
			JsonObject parsed = GSON.fromJson(json, JsonObject.class);
			List<Guide> found = GSON.fromJson(parsed.getAsJsonArray("guides"),
				new TypeToken<List<Guide>>() { }.getType());
			guides = found == null ? List.of() : List.copyOf(found);
			AIBrainMod.LOGGER.info("Loaded {} guides from {}", guides.size(), root);
		} catch (IOException | RuntimeException error) {
			AIBrainMod.LOGGER.warn("Could not load guides: {}", error.toString());
			guides = List.of();
		}
		loaded = true;
	}

	private static void ensureLoaded() {
		if (!loaded) {
			load();
		}
	}

	public static int size() {
		ensureLoaded();
		return guides.size();
	}

	/** Keyword search over title, keywords and summary. Returns the best matches. */
	public static List<Guide> search(String query, String category, int limit) {
		ensureLoaded();
		String needle = query == null ? "" : query.toLowerCase(Locale.ROOT).trim();
		String[] terms = needle.split("\\s+");
		List<Scored> scored = new ArrayList<>();
		for (Guide guide : guides) {
			if (category != null && !category.isBlank()
				&& !guide.category().equalsIgnoreCase(category.trim())) {
				continue;
			}
			int score = 0;
			String title = guide.title().toLowerCase(Locale.ROOT);
			String summary = guide.summary().toLowerCase(Locale.ROOT);
			String keywords = String.join(" ", guide.keywords()).toLowerCase(Locale.ROOT);
			for (String term : terms) {
				if (term.isBlank()) {
					continue;
				}
				if (title.contains(term)) {
					score += 8;
				}
				if (keywords.contains(term)) {
					score += 5;
				}
				if (summary.contains(term)) {
					score += 2;
				}
				if (guide.id().toLowerCase(Locale.ROOT).contains(term)) {
					score += 3;
				}
			}
			if (score > 0) {
				scored.add(new Scored(guide, score));
			}
		}
		scored.sort(Comparator.comparingInt(Scored::score).reversed());
		List<Guide> result = new ArrayList<>();
		for (Scored entry : scored) {
			if (result.size() >= Math.max(1, Math.min(10, limit))) {
				break;
			}
			result.add(entry.guide());
		}
		return result;
	}

	public static String read(String id, int maxChars) {
		ensureLoaded();
		if (id == null || id.isBlank()) {
			return null;
		}
		Path file = root.resolve(id + ".md");
		if (!file.normalize().startsWith(root.normalize()) || !Files.isRegularFile(file)) {
			return null;
		}
		try {
			String text = Files.readString(file, StandardCharsets.UTF_8);
			return text.length() > maxChars ? text.substring(0, maxChars) + "\n…[truncated]" : text;
		} catch (IOException error) {
			return null;
		}
	}

	private record Scored(Guide guide, int score) {
	}
}
