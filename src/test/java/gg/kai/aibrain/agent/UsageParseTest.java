package gg.kai.aibrain.agent;

import com.google.gson.JsonObject;
import com.google.gson.JsonParser;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

class UsageParseTest {

	private static JsonObject deepSeekResponse() {
		return JsonParser.parseString("""
			{"model":"deepseek-chat",
			 "usage":{"prompt_tokens":8123,"completion_tokens":210,"total_tokens":8333,
			          "prompt_cache_hit_tokens":6400,"prompt_cache_miss_tokens":1723},
			 "choices":[{"message":{"role":"assistant","content":"ok"}}]}
			""").getAsJsonObject();
	}

	@Test
	void readsCacheSplit() {
		Usage usage = Usage.from(deepSeekResponse(), 30_000);
		assertEquals(8123, usage.prompt());
		assertEquals(210, usage.completion());
		assertEquals(6400, usage.cacheHit());
		assertEquals(1723, usage.cacheMiss());
		assertFalse(usage.estimated());
	}

	@Test
	void withoutCacheFieldsEverythingIsAMiss() {
		JsonObject response = JsonParser.parseString("""
			{"usage":{"prompt_tokens":900,"completion_tokens":40}}
			""").getAsJsonObject();
		Usage usage = Usage.from(response, 3000);
		assertEquals(900, usage.prompt());
		assertEquals(0, usage.cacheHit());
		assertEquals(900, usage.cacheMiss());
		assertFalse(usage.estimated());
	}

	@Test
	void partialSplitCountsTheRestAsMiss() {
		JsonObject response = JsonParser.parseString("""
			{"usage":{"prompt_tokens":1000,"completion_tokens":0,"prompt_cache_hit_tokens":700}}
			""").getAsJsonObject();
		Usage usage = Usage.from(response, 3500);
		assertEquals(700, usage.cacheHit());
		assertEquals(300, usage.cacheMiss());
	}

	@Test
	void reasoningTokensAreKeptApart() {
		JsonObject response = JsonParser.parseString("""
			{"usage":{"prompt_tokens":100,"completion_tokens":50,
			          "completion_tokens_details":{"reasoning_tokens":30}}}
			""").getAsJsonObject();
		Usage usage = Usage.from(response, 350);
		assertEquals(30, usage.reasoning());
	}

	@Test
	void missingUsageIsEstimatedFromRequestSize() {
		Usage usage = Usage.from(new JsonObject(), 700);
		assertEquals(200, usage.prompt());
		assertEquals(200, usage.cacheMiss());
		assertEquals(0, usage.completion());
		assertTrue(usage.estimated());
		// 3.5 chars per token, rounded up
		assertEquals(1, Usage.from(new JsonObject(), 1).prompt());
	}
}
