package gg.kai.aibrain.agent;

import com.google.gson.Gson;
import com.google.gson.JsonArray;
import com.google.gson.JsonObject;
import com.google.gson.JsonParser;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;

import gg.kai.aibrain.config.AIBrainConfig;

/**
 * Minimal OpenAI-compatible chat client. Only depends on the public
 * /chat/completions contract with tool calling, so DeepSeek, OpenAI, Groq,
 * vLLM, Ollama and any other compatible gateway work by changing baseUrl.
 */
public final class LlmClient {
	private static final Gson GSON = new Gson();
	private final HttpClient http = HttpClient.newBuilder()
		.connectTimeout(Duration.ofSeconds(15))
		.build();

	public boolean isConfigured() {
		return !AIBrainConfig.apiKey().isBlank();
	}

	public CompletableFuture<JsonObject> chat(JsonArray messages, JsonArray tools) {
		String base = AIBrainConfig.baseUrl().replaceAll("/+$", "");
		JsonObject body = new JsonObject();
		body.addProperty("model", AIBrainConfig.model());
		body.addProperty("temperature", AIBrainConfig.llm().has("temperature")
			? AIBrainConfig.llm().get("temperature").getAsDouble() : 0.2);
		body.addProperty("max_tokens", AIBrainConfig.maxTokens());
		body.addProperty("stream", false);
		body.add("messages", messages);
		if (tools != null && !tools.isEmpty()) {
			body.add("tools", tools);
			body.addProperty("tool_choice", "auto");
		}

		// TOK-1: the meter needs the request size (fallback estimate) and the
		// real round-trip time; both travel back inside the response object.
		String payload = GSON.toJson(body);
		HttpRequest timedRequest = HttpRequest.newBuilder(URI.create(base + "/chat/completions"))
			.header("Authorization", "Bearer " + AIBrainConfig.apiKey())
			.header("Content-Type", "application/json")
			.timeout(Duration.ofSeconds(AIBrainConfig.timeoutSeconds()))
			.POST(HttpRequest.BodyPublishers.ofString(payload))
			.build();
		long startedNanos = System.nanoTime();

		return http.sendAsync(timedRequest, HttpResponse.BodyHandlers.ofString())
			.thenApply(response -> {
				if (response.statusCode() != 200) {
					throw new IllegalStateException("LLM HTTP " + response.statusCode() + ": " + truncate(response.body()));
				}
				JsonObject json = JsonParser.parseString(response.body()).getAsJsonObject();
				if (json.has("error")) {
					throw new IllegalStateException("LLM error: " + truncate(json.get("error").toString()));
				}
				json.addProperty("_latencyMs", (System.nanoTime() - startedNanos) / 1_000_000L);
				json.addProperty("_promptChars", payload.length());
				return json;
			});
	}

	private static String truncate(String text) {
		if (text == null) {
			return "";
		}
		return text.length() <= 600 ? text : text.substring(0, 600) + "...";
	}
}
