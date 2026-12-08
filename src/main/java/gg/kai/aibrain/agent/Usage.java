package gg.kai.aibrain.agent;

import com.google.gson.JsonObject;

/**
 * Token counts of one LLM call, in the shape the usage log expects.
 *
 * <p>Providers differ: DeepSeek reports a cache hit/miss split, OpenAI-compatible
 * gateways often only send {@code prompt_tokens}. Missing fields count as zero;
 * a response without any {@code usage} block is estimated from the request size
 * and flagged, so a report can mark the number as approximate instead of
 * pretending it was measured (TOK-1).</p>
 */
public record Usage(int prompt, int completion, int cacheHit, int cacheMiss, int reasoning,
					boolean estimated) {

	/** Reads the {@code usage} block of a chat-completions response. */
	public static Usage from(JsonObject response, int promptChars) {
		if (response == null || !response.has("usage") || !response.get("usage").isJsonObject()) {
			return estimatedFromChars(promptChars);
		}
		JsonObject usage = response.getAsJsonObject("usage");
		int prompt = integer(usage, "prompt_tokens");
		int completion = integer(usage, "completion_tokens");
		int hit = integer(usage, "prompt_cache_hit_tokens");
		int miss = integer(usage, "prompt_cache_miss_tokens");
		int reasoning = 0;
		if (usage.has("completion_tokens_details")
			&& usage.get("completion_tokens_details").isJsonObject()) {
			reasoning = integer(usage.getAsJsonObject("completion_tokens_details"), "reasoning_tokens");
		}
		if (miss == 0 && prompt > hit) {
			// No explicit split (or a partial one): whatever was not a hit was billed as a miss.
			miss = prompt - hit;
		}
		return new Usage(prompt, completion, hit, miss, reasoning, false);
	}

	/** Rough estimate for providers without a usage block: one token per 3.5 chars. */
	public static Usage estimatedFromChars(int promptChars) {
		int tokens = (int) Math.ceil(Math.max(0, promptChars) / 3.5);
		return new Usage(tokens, 0, 0, tokens, 0, true);
	}

	private static int integer(JsonObject json, String key) {
		if (json == null || !json.has(key) || json.get(key).isJsonNull()) {
			return 0;
		}
		try {
			return json.get(key).getAsInt();
		} catch (RuntimeException exception) {
			return 0;
		}
	}
}
