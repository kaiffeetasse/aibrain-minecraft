package gg.kai.aibrain.agent;

import com.google.gson.JsonObject;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

class UsageMeterTest {

	private static JsonObject configuredPrice() {
		JsonObject llm = new JsonObject();
		JsonObject price = new JsonObject();
		price.addProperty("currency", "USD");
		JsonObject perMillion = new JsonObject();
		perMillion.addProperty("inputHit", 0.006);
		perMillion.addProperty("inputMiss", 0.30);
		perMillion.addProperty("output", 1.20);
		price.add("perMillion", perMillion);
		llm.add("price", price);
		return llm;
	}

	@Test
	void sumsCallsPhasesAndCost(@TempDir Path dir) {
		UsageMeter meter = new UsageMeter(dir, configuredPrice(), "abc1234");
		meter.tag("B1-wood-10", 2, "A");
		meter.start("20261207-101501-0001", "hol 10 holz", "bench", "A");

		// (600*0.006 + 400*0.30 + 200*1.20) / 1e6 = 363.6 / 1e6
		Usage first = new Usage(1000, 200, 600, 400, 0, false);
		String line = meter.addLlm(UsageMeter.Phase.LOOP, "deepseek-chat", first, 1200L);
		assertTrue(line.contains("phase=LOOP"));
		assertTrue(line.contains("prompt=1000"));
		assertTrue(line.contains("usd=0.000364"));

		meter.addLlm(UsageMeter.Phase.LOOP, "deepseek-chat",
			new Usage(1000, 0, 1000, 0, 0, false), 800L);
		meter.addToolCall("scan_blocks");
		meter.addToolCall("move_to");
		meter.addToolCall("move_to");

		JsonObject record = meter.finish("OK", "fertig");
		assertNotNull(record);
		assertEquals("aibrain.usage/1", record.get("schema").getAsString());
		assertEquals("20261207-101501-0001", record.get("task_id").getAsString());
		assertEquals("B1-wood-10", record.get("bench_id").getAsString());
		assertEquals(2, record.get("rep").getAsInt());
		assertEquals("A", record.get("variant").getAsString());

		JsonObject llm = record.getAsJsonObject("llm");
		assertEquals(2, llm.get("calls").getAsInt());
		assertEquals(2000, llm.get("prompt").getAsInt());
		assertEquals(200, llm.get("completion").getAsInt());
		assertEquals(1600, llm.get("cacheHit").getAsInt());
		assertEquals(400, llm.get("cacheMiss").getAsInt());
		assertEquals(2000, llm.get("latencyMs").getAsInt());
		// 363.6 + (1000*0.006) = 369.6 -> 0.0003696 USD
		assertEquals(0.0003696, llm.get("usd").getAsDouble(), 1e-12);
		assertFalse(llm.get("estimated").getAsBoolean());

		JsonObject loop = record.getAsJsonObject("by_phase").getAsJsonObject("LOOP");
		assertEquals(2, loop.get("calls").getAsInt());
		assertEquals(0.0003696, loop.get("usd").getAsDouble(), 1e-12);

		JsonObject tools = record.getAsJsonObject("tool_calls");
		assertEquals(3, tools.get("total").getAsInt());
		assertEquals(2, tools.getAsJsonObject("by_name").get("move_to").getAsInt());

		// BIZ-2 AC4: the role id travels with the record; default is the allrounder.
		assertEquals("allrounder", record.get("role").getAsString());
		UsageMeter.roleId = "farmer";
		try {
			UsageMeter second = new UsageMeter(dir, configuredPrice(), "abc1234");
			second.start("20261209-030000-0002", "pflanze", "bench", "A");
			assertEquals("farmer", second.finish("OK", "ok").get("role").getAsString());
		} finally {
			UsageMeter.roleId = "allrounder";
		}
		assertEquals("abc1234", record.get("commit").getAsString());
		assertEquals("OK", record.get("outcome").getAsString());
	}

	@Test
	void writesOneLinePerTaskAndLastLineReadsIt(@TempDir Path dir) throws Exception {
		UsageMeter meter = new UsageMeter(dir, configuredPrice(), null);
		meter.start("20261207-110000-abcd", "task one", "lab", "A");
		meter.addLlm(UsageMeter.Phase.LOOP, "deepseek-chat",
			new Usage(10, 2, 0, 10, 0, false), 5L);
		meter.finish("OK", "done");
		meter.start("20261207-110100-abce", "task two", "lab", "A");
		meter.finish("FAIL", "boom");

		Path file = dir.resolve("usage.jsonl");
		List<String> lines = Files.readAllLines(file);
		assertEquals(2, lines.size());
		assertEquals("20261207-110100-abce",
			UsageMeter.lastLine(file) == null ? "" : com.google.gson.JsonParser
				.parseString(UsageMeter.lastLine(file)).getAsJsonObject().get("task_id").getAsString());
	}

	@Test
	void finishTwiceWritesNothingNew(@TempDir Path dir) throws Exception {
		UsageMeter meter = new UsageMeter(dir, configuredPrice(), "x");
		meter.start("t1", "text", "command", "A");
		assertNotNull(meter.finish("OK", "done"));
		assertNull(meter.finish("OK", "again"));
		assertEquals(1, Files.readAllLines(dir.resolve("usage.jsonl")).size());
	}

	@Test
	void estimatesMissingUsage(@TempDir Path dir) {
		UsageMeter meter = new UsageMeter(dir, configuredPrice(), "x");
		meter.start("t1", "text", "command", "A");
		meter.addLlm(UsageMeter.Phase.LOOP, "local", Usage.from(new JsonObject(), 350), 0L);
		JsonObject record = meter.finish("OK", "done");
		JsonObject llm = record.getAsJsonObject("llm");
		assertEquals(100, llm.get("prompt").getAsInt());
		assertTrue(llm.get("estimated").getAsBoolean());
		assertEquals("A", record.get("variant").getAsString());
	}

	@Test
	void countingOverheadStaysBelowOneMillisecondPerCall(@TempDir Path dir) {
		UsageMeter meter = new UsageMeter(dir, configuredPrice(), "x");
		meter.start("t1", "text", "bench", "A");
		Usage usage = new Usage(1000, 100, 500, 500, 0, false);
		for (int warmup = 0; warmup < 1000; warmup++) {
			meter.addLlm(UsageMeter.Phase.LOOP, "deepseek-chat", usage, 1L);
		}
		// Best of five: a shared CI runner can stall any single round, a real
		// slowdown of addLlm makes all of them slow.
		long bestMs = Long.MAX_VALUE;
		for (int round = 0; round < 5; round++) {
			long start = System.nanoTime();
			for (int call = 0; call < 10_000; call++) {
				meter.addLlm(UsageMeter.Phase.LOOP, "deepseek-chat", usage, 1L);
			}
			bestMs = Math.min(bestMs, (System.nanoTime() - start) / 1_000_000L);
		}
		assertTrue(bestMs < 50, "10k addLlm took " + bestMs + " ms at best (AC7: < 50 ms)");
	}
}
