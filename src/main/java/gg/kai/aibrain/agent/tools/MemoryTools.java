package gg.kai.aibrain.agent.tools;

import com.google.gson.JsonArray;
import com.google.gson.JsonElement;
import com.google.gson.JsonObject;

import java.util.ArrayList;
import java.util.List;

import gg.kai.aibrain.agent.AgentTool;
import gg.kai.aibrain.agent.ToolCallResult;
import gg.kai.aibrain.agent.ToolRegistry;
import gg.kai.aibrain.memory.MemoryStore;
import gg.kai.aibrain.memory.SkillStore;

import static gg.kai.aibrain.agent.ToolRegistry.bool;
import static gg.kai.aibrain.agent.ToolRegistry.integer;
import static gg.kai.aibrain.agent.ToolRegistry.props;
import static gg.kai.aibrain.agent.ToolRegistry.schema;
import static gg.kai.aibrain.agent.ToolRegistry.string;

/** Persistent learning: skills and facts survive server restarts. */
public final class MemoryTools {
	private MemoryTools() {
	}

	public static void register(ToolRegistry registry) {
		registry.register(saveSkillTool());
		registry.register(listSkillsTool());
		registry.register(recallSkillsTool());
		registry.register(rememberTool());
		registry.register(recallTool());
	}

	private static AgentTool saveSkillTool() {
		JsonObject properties = props(
			"name", string("Short skill name, e.g. build_plank_wall"),
			"when_to_use", string("One sentence describing when this procedure applies"));
		properties.add("steps", string("Tool sequence that worked, as a JSON array of strings"));
		properties.add("notes", string("Pitfalls or corrections discovered"));
		properties.add("success", bool("Whether the procedure actually succeeded"));
		return ToolRegistry.tool("save_skill",
			"Stores a reusable procedure in the persistent skill library so future tasks can reuse it. "
				+ "Call it after a task that taught you something generalizable.",
			schema(properties, "name", "when_to_use", "steps"),
			(bot, args) -> {
				List<String> steps = new ArrayList<>();
				JsonElement raw = args.get("steps");
				if (raw != null && raw.isJsonArray()) {
					for (JsonElement step : raw.getAsJsonArray()) {
						steps.add(step.getAsString());
					}
				} else if (raw != null) {
					steps.add(raw.getAsString());
				}
				boolean success = !args.has("success") || args.get("success").getAsBoolean();
				SkillStore.save(
					args.get("name").getAsString(),
					args.get("when_to_use").getAsString(),
					steps,
					args.has("notes") ? args.get("notes").getAsString() : "",
					success);
				JsonObject json = new JsonObject();
				json.addProperty("ok", true);
				json.addProperty("saved", args.get("name").getAsString());
				return ToolCallResult.immediate(json.toString());
			});
	}

	private static AgentTool listSkillsTool() {
		return ToolRegistry.tool("list_skills",
			"Lists stored skills with their success counters.",
			schema(props(), new String[0]),
			(bot, args) -> {
				JsonArray skills = new JsonArray();
				for (JsonObject skill : SkillStore.all()) {
					skills.add(skill);
				}
				JsonObject json = new JsonObject();
				json.addProperty("ok", true);
				json.addProperty("count", skills.size());
				json.add("skills", skills);
				return ToolCallResult.immediate(json.toString());
			});
	}

	private static AgentTool recallSkillsTool() {
		JsonObject properties = props("query", string("Words describing the current problem"));
		return ToolRegistry.tool("recall_skills",
			"Finds stored skills relevant to a problem by keyword overlap.",
			schema(properties, "query"),
			(bot, args) -> {
				JsonArray skills = new JsonArray();
				for (JsonObject skill : SkillStore.search(args.get("query").getAsString(), 5)) {
					skills.add(skill);
				}
				JsonObject json = new JsonObject();
				json.addProperty("ok", true);
				json.addProperty("count", skills.size());
				json.add("skills", skills);
				return ToolCallResult.immediate(json.toString());
			});
	}

	private static AgentTool rememberTool() {
		JsonObject properties = props(
			"key", string("Short key, e.g. base_chest_location"),
			"value", string("Fact to remember, e.g. 'chest with cobblestone at 12 -60 4'"));
		return ToolRegistry.tool("remember",
			"Stores a durable fact (location, agreement, preference) that future tasks can recall.",
			schema(properties, "key", "value"),
			(bot, args) -> {
				MemoryStore.remember(args.get("key").getAsString(), args.get("value").getAsString());
				JsonObject json = new JsonObject();
				json.addProperty("ok", true);
				return ToolCallResult.immediate(json.toString());
			});
	}

	private static AgentTool recallTool() {
		JsonObject properties = props("query", string("Words to search stored facts for"));
		properties.add("limit", integer("Maximum entries, default 5"));
		return ToolRegistry.tool("recall",
			"Looks up stored facts by keyword.",
			schema(properties, "query"),
			(bot, args) -> {
				int limit = Math.max(1, Math.min(20, args.has("limit") ? args.get("limit").getAsInt() : 5));
				JsonArray matches = new JsonArray();
				for (String[] entry : MemoryStore.recall(args.get("query").getAsString(), limit)) {
					JsonObject item = new JsonObject();
					item.addProperty("key", entry[0]);
					item.addProperty("value", entry[1]);
					matches.add(item);
				}
				JsonObject json = new JsonObject();
				json.addProperty("ok", true);
				json.addProperty("count", matches.size());
				json.add("facts", matches);
				return ToolCallResult.immediate(json.toString());
			});
	}
}
