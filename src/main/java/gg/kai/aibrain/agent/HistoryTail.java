package gg.kai.aibrain.agent;

import com.google.gson.JsonElement;
import com.google.gson.JsonObject;
import com.google.gson.JsonParser;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;

/**
 * WEB-3: the last tasks from {@code usage.jsonl} (TOK-1), compacted for RCON.
 *
 * <p>WEB-3 keeps no second history file. Broken lines (a half-written tail after
 * a crash) are skipped instead of failing the whole answer.</p>
 */
public final class HistoryTail {
	private HistoryTail() {
	}

	/** Newest last, at most {@code limit} (1..50). Missing file yields an empty list. */
	public static List<JsonObject> read(Path file, int limit) throws IOException {
		int capped = Math.max(1, Math.min(50, limit));
		if (file == null || !Files.isRegularFile(file)) {
			return List.of();
		}
		List<String> lines = Files.readAllLines(file, StandardCharsets.UTF_8);
		List<JsonObject> tasks = new ArrayList<>();
		for (int index = lines.size() - 1; index >= 0 && tasks.size() < capped; index--) {
			String line = lines.get(index).trim();
			if (line.isEmpty()) {
				continue;
			}
			try {
				JsonElement parsed = JsonParser.parseString(line);
				if (!parsed.isJsonObject()) {
					continue;
				}
				tasks.add(compact(parsed.getAsJsonObject()));
			} catch (RuntimeException broken) {
				// A truncated last line is expected after a crash; skip it.
			}
		}
		java.util.Collections.reverse(tasks);
		return tasks;
	}

	/** Keeps the fields the web panel shows and drops the rest. */
	public static JsonObject compact(JsonObject record) {
		JsonObject task = new JsonObject();
		copy(record, task, "task_id");
		copy(record, task, "task");
		copy(record, task, "source");
		copy(record, task, "started");
		copy(record, task, "ended");
		copy(record, task, "duration_ms");
		copy(record, task, "outcome");
		copy(record, task, "detail");
		copy(record, task, "role");
		JsonElement llm = record.get("llm");
		if (llm != null && llm.isJsonObject()) {
			JsonObject source = llm.getAsJsonObject();
			JsonObject target = new JsonObject();
			copy(source, target, "calls");
			copy(source, target, "prompt");
			copy(source, target, "completion");
			copy(source, target, "usd");
			copy(source, target, "estimated");
			task.add("llm", target);
		}
		JsonElement tools = record.get("tool_calls");
		if (tools != null && tools.isJsonObject() && tools.getAsJsonObject().has("total")) {
			JsonObject target = new JsonObject();
			target.add("total", tools.getAsJsonObject().get("total"));
			task.add("tool_calls", target);
		}
		return task;
	}

	private static void copy(JsonObject from, JsonObject to, String key) {
		JsonElement value = from.get(key);
		if (value != null && !value.isJsonNull()) {
			to.add(key, value);
		}
	}
}
