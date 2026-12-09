package gg.kai.aibrain.agent;

import com.google.gson.JsonObject;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

/** WEB-3 3a: {@code aibrain history} reads the TOK-1 file, never a second one. */
class HistoryTailTest {

	private static String line(String id, String outcome) {
		return "{\"schema\":\"aibrain.usage/1\",\"task_id\":\"" + id + "\",\"task\":\"chop wood\","
			+ "\"source\":\"web\",\"started\":\"2026-12-09T10:15:00\",\"ended\":\"2026-12-09T10:15:09\","
			+ "\"duration_ms\":9000,\"outcome\":\"" + outcome + "\",\"detail\":\"ok\","
			+ "\"llm\":{\"calls\":2,\"prompt\":900,\"completion\":40,\"usd\":0.0012,\"estimated\":false,"
			+ "\"cacheHit\":0,\"cacheMiss\":900},\"tool_calls\":{\"total\":5,\"by_name\":{\"move_to\":5}}}";
	}

	@Test
	void returnsNewestLastAndSkipsBrokenLines(@TempDir Path directory) throws Exception {
		Path file = directory.resolve("usage.jsonl");
		Files.writeString(file, String.join("\n", line("t1", "OK"), line("t2", "FAIL"),
			"{\"schema\":\"aibrain.usage/1\",\"task_id\":\"trunc") + "\n");

		List<JsonObject> tasks = HistoryTail.read(file, 10);
		assertEquals(2, tasks.size());
		assertEquals("t1", tasks.get(0).get("task_id").getAsString());
		assertEquals("FAIL", tasks.get(1).get("outcome").getAsString());
		assertEquals(9000, tasks.get(1).get("duration_ms").getAsLong());
		assertEquals(2, tasks.get(1).getAsJsonObject("llm").get("calls").getAsInt());
		assertEquals(5, tasks.get(1).getAsJsonObject("tool_calls").get("total").getAsInt());
		assertFalse(tasks.get(1).getAsJsonObject("llm").has("cacheMiss"), "unused fields are dropped");
	}

	@Test
	void limitKeepsTheNewestTasks(@TempDir Path directory) throws Exception {
		Path file = directory.resolve("usage.jsonl");
		StringBuilder text = new StringBuilder();
		for (int index = 0; index < 5; index++) {
			text.append(line("t" + index, "OK")).append('\n');
		}
		Files.writeString(file, text.toString());

		List<JsonObject> tasks = HistoryTail.read(file, 2);
		assertEquals(2, tasks.size());
		assertEquals("t3", tasks.get(0).get("task_id").getAsString());
		assertEquals("t4", tasks.get(1).get("task_id").getAsString());
	}

	@Test
	void missingFileIsAnEmptyHistory(@TempDir Path directory) throws Exception {
		assertTrue(HistoryTail.read(directory.resolve("nope.jsonl"), 5).isEmpty());
	}
}
