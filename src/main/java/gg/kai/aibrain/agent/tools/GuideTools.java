package gg.kai.aibrain.agent.tools;

import com.google.gson.JsonArray;
import com.google.gson.JsonObject;

import java.util.List;

import gg.kai.aibrain.agent.ToolCallResult;
import gg.kai.aibrain.agent.ToolRegistry;
import gg.kai.aibrain.memory.GuideStore;

/** Agent tools for the categorized guide library. */
public final class GuideTools {
	private GuideTools() {
	}

	public static void register(ToolRegistry registry) {
		registry.register(ToolRegistry.tool("guide_search",
			"Search the local Minecraft guide library (survival, combat, mobs, nether, farming, redstone, building). "
				+ "Use it before guessing mechanics, recipes or mob behaviour.",
			searchSchema(),
			(bot, args) -> {
				String query = args.has("query") ? args.get("query").getAsString() : "";
				String category = args.has("category") ? args.get("category").getAsString() : null;
				int limit = args.has("limit") ? args.get("limit").getAsInt() : 3;
				List<GuideStore.Guide> hits = GuideStore.search(query, category, limit);
				JsonObject json = new JsonObject();
				json.addProperty("ok", true);
				json.addProperty("count", hits.size());
				JsonArray array = new JsonArray();
				for (GuideStore.Guide guide : hits) {
					JsonObject item = new JsonObject();
					item.addProperty("id", guide.id());
					item.addProperty("title", guide.title());
					item.addProperty("category", guide.category());
					item.addProperty("summary", guide.summary());
					array.add(item);
				}
				json.add("guides", array);
				return ToolCallResult.immediate(json.toString());
			}));
		registry.register(ToolRegistry.tool("guide_read",
			"Read one guide by id (from guide_search). Returns the plain-text guide, truncated to max_chars.",
			readSchema(),
			(bot, args) -> {
				String id = args.has("id") ? args.get("id").getAsString() : "";
				int maxChars = args.has("max_chars") ? args.get("max_chars").getAsInt() : 4000;
				String text = GuideStore.read(id, Math.max(500, Math.min(12000, maxChars)));
				JsonObject json = new JsonObject();
				if (text == null) {
					json.addProperty("ok", false);
					json.addProperty("error", "unknown guide id: " + id);
				} else {
					json.addProperty("ok", true);
					json.addProperty("id", id);
					json.addProperty("text", text);
				}
				return ToolCallResult.immediate(json.toString());
			}));
	}

	private static JsonObject searchSchema() {
		JsonObject properties = new JsonObject();
		properties.add("query", field("string", "Search terms, e.g. 'blaze rod' or 'tame wolf'"));
		properties.add("category", field("string",
			"Optional: survival, combat, mobs, nether, farming, redstone, building"));
		properties.add("limit", field("integer", "Max results, default 3"));
		JsonObject schema = new JsonObject();
		schema.addProperty("type", "object");
		schema.add("properties", properties);
		JsonArray required = new JsonArray();
		required.add("query");
		schema.add("required", required);
		return schema;
	}

	private static JsonObject readSchema() {
		JsonObject properties = new JsonObject();
		properties.add("id", field("string", "Guide id from guide_search, e.g. combat/bow"));
		properties.add("max_chars", field("integer", "Max characters to return, default 4000"));
		JsonObject schema = new JsonObject();
		schema.addProperty("type", "object");
		schema.add("properties", properties);
		JsonArray required = new JsonArray();
		required.add("id");
		schema.add("required", required);
		return schema;
	}

	private static JsonObject field(String type, String description) {
		JsonObject field = new JsonObject();
		field.addProperty("type", type);
		field.addProperty("description", description);
		return field;
	}
}
