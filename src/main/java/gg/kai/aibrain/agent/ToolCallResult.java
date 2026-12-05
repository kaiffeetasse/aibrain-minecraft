package gg.kai.aibrain.agent;

import com.google.gson.JsonObject;
import gg.kai.aibrain.bot.BotTask;

/**
 * Result of a tool invocation: either an immediate JSON observation or a
 * deterministic {@link BotTask} that the agent loop ticks on the server thread.
 */
public record ToolCallResult(String json, BotTask task) {
	public static ToolCallResult immediate(String json) {
		return new ToolCallResult(json, null);
	}

	public static ToolCallResult action(BotTask task) {
		return new ToolCallResult(null, task);
	}

	public boolean isImmediate() {
		return task == null;
	}

	public static ToolCallResult error(String message) {
		JsonObject json = new JsonObject();
		json.addProperty("ok", false);
		json.addProperty("error", message);
		return new ToolCallResult(json.toString(), null);
	}
}
