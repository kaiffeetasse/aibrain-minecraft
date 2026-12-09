package gg.kai.aibrain.agent;

import com.google.gson.Gson;
import com.google.gson.JsonArray;
import com.google.gson.JsonElement;
import com.google.gson.JsonObject;

import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

/**
 * WEB-3: the single {@code aibrain live} snapshot, built without Minecraft
 * classes so a unit test can cover the shape and the size cap.
 *
 * <p>{@link #build} assembles the document; {@link #fit} guarantees the answer
 * stays under {@value #MAX_BYTES} bytes — RCON does not like long packets, and
 * the web hub would otherwise parse a truncated string as invalid JSON.</p>
 */
public final class LiveJson {
	public static final int MAX_BYTES = 3500;
	private static final Gson GSON = new Gson();

	private LiveJson() {
	}

	/**
	 * @param agentState one of {@code idle|thinking|acting}
	 * @param taskId     id of the running task, or null when idle
	 * @param bot        {@code CoreTools.snapshot(bot)} without {@code entities}, or null
	 * @param queue      jobs from CMP-1, or null while the queue does not exist yet
	 */
	public static JsonObject build(String agentState, String agentDetail, String lastResult,
			String taskId, String taskText, String source, int step, int maxSteps, String startedAt,
			JsonObject bot, JsonObject mode, JsonArray queue, long eventSeq) {
		JsonObject json = new JsonObject();
		json.addProperty("v", 1);
		json.addProperty("ts", System.currentTimeMillis());

		JsonObject agent = new JsonObject();
		agent.addProperty("state", agentState == null ? "idle" : agentState);
		agent.addProperty("detail", agentDetail == null ? "" : agentDetail);
		agent.addProperty("lastResult", lastResult == null ? "" : lastResult);
		if (taskId == null) {
			agent.add("task", null);
		} else {
			JsonObject task = new JsonObject();
			task.addProperty("id", taskId);
			task.addProperty("text", taskText == null ? "" : taskText);
			task.addProperty("source", source == null ? "command" : source);
			task.addProperty("step", step);
			task.addProperty("maxSteps", maxSteps);
			if (startedAt != null) {
				task.addProperty("startedAt", startedAt);
			}
			agent.add("task", task);
		}
		json.add("agent", agent);

		if (bot == null) {
			json.add("bot", null);
		} else {
			JsonObject compact = new JsonObject();
			for (String key : List.of("pos", "dimension", "health", "food", "held", "gamemode", "inventory")) {
				if (bot.has(key)) {
					compact.add(key, bot.get(key));
				}
			}
			json.add("bot", compact);
		}
		if (mode == null) {
			json.add("mode", null);
		} else {
			json.add("mode", mode);
		}
		json.add("queue", queue == null ? new JsonArray() : queue);
		json.addProperty("eventSeq", eventSeq);
		return json;
	}

	/**
	 * Shrinks the snapshot until it fits into {@value #MAX_BYTES} UTF-8 bytes:
	 * first the inventory loses its smallest stacks, then the whole inventory,
	 * then the trail-free document carries {@code "truncated":true}.
	 */
	public static JsonObject fit(JsonObject json) {
		byte[] encoded = GSON.toJson(json).getBytes(StandardCharsets.UTF_8);
		if (encoded.length <= MAX_BYTES) {
			return json;
		}
		json.addProperty("truncated", true);
		JsonElement botElement = json.get("bot");
		if (botElement != null && botElement.isJsonObject()) {
			JsonObject bot = botElement.getAsJsonObject();
			JsonElement inventory = bot.get("inventory");
			if (inventory != null && inventory.isJsonObject()) {
				JsonObject source = inventory.getAsJsonObject();
				List<Map.Entry<String, JsonElement>> entries = new ArrayList<>(source.entrySet());
				entries.sort((a, b) -> Integer.compare(intValue(b.getValue()), intValue(a.getValue())));
				JsonObject kept = new JsonObject();
				for (int index = 0; index < entries.size(); index++) {
					kept.add(entries.get(index).getKey(), entries.get(index).getValue());
					bot.add("inventory", kept);
					if (size(json) <= MAX_BYTES) {
						return json;
					}
				}
			}
			bot.remove("inventory");
			if (size(json) <= MAX_BYTES) {
				return json;
			}
		}
		return json;
	}

	private static int intValue(JsonElement element) {
		try {
			return element.getAsInt();
		} catch (RuntimeException exception) {
			return 0;
		}
	}

	public static int size(JsonObject json) {
		return GSON.toJson(json).getBytes(StandardCharsets.UTF_8).length;
	}
}
