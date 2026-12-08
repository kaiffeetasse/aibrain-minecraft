package gg.kai.aibrain.config;

import com.google.gson.Gson;
import com.google.gson.GsonBuilder;
import com.google.gson.JsonObject;
import net.fabricmc.loader.api.FabricLoader;

import java.io.IOException;
import java.net.http.HttpClient;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;

import gg.kai.aibrain.AIBrainMod;
import gg.kai.aibrain.body.BodyBackend;
import gg.kai.aibrain.body.LocalBody;
import gg.kai.aibrain.body.RemoteBody;

/**
 * Persistent configuration. Secrets are never written here: the API key is
 * read from AIBRAIN_API_KEY or DEEPSEEK_API_KEY first.
 */
public final class AIBrainConfig {
	private static final Gson GSON = new GsonBuilder().setPrettyPrinting().create();
	private static Path path;
	private static JsonObject root = new JsonObject();

	public static final String DEFAULT_BASE_URL = "https://api.deepseek.com";
	public static final String DEFAULT_MODEL = "deepseek-chat";
	public static final String DEFAULT_BODY_MODE = "local";
	public static final String DEFAULT_BODY_URL = "http://127.0.0.1:18799";

	private static BodyBackend body;
	private static String bodyKey;

	private AIBrainConfig() {
	}

	public static void load() {
		path = FabricLoader.getInstance().getConfigDir().resolve("aibrain.json");
		if (Files.exists(path)) {
			try {
				root = GSON.fromJson(Files.readString(path, StandardCharsets.UTF_8), JsonObject.class);
				if (root == null) {
					root = new JsonObject();
				}
			} catch (Exception exception) {
				AIBrainMod.LOGGER.error("Could not read {}; using defaults", path, exception);
				root = new JsonObject();
			}
		}
		boolean changed = false;
		if (!root.has("profile")) {
			root.addProperty("profile", "strict_survival");
			changed = true;
		}
		if (!root.has("llm")) {
			JsonObject llm = new JsonObject();
			llm.addProperty("baseUrl", DEFAULT_BASE_URL);
			llm.addProperty("model", DEFAULT_MODEL);
			llm.addProperty("maxTokens", 4096);
			llm.addProperty("temperature", 0.2);
			llm.addProperty("timeoutSeconds", 120);
			root.add("llm", llm);
			changed = true;
		}
		// TOK-1: token prices are configuration. DeepSeek peak prices as of
		// 2026-12-07 (docs/stories/TOK-1, AI-1); verify before a baseline run.
		JsonObject llmBlock = root.getAsJsonObject("llm");
		if (!llmBlock.has("price")) {
			JsonObject price = new JsonObject();
			price.addProperty("currency", "USD");
			JsonObject perMillion = new JsonObject();
			perMillion.addProperty("inputHit", 0.006);
			perMillion.addProperty("inputMiss", 0.30);
			perMillion.addProperty("output", 1.20);
			price.add("perMillion", perMillion);
			price.addProperty("source", "https://api-docs.deepseek.com/quick_start/pricing (2026-12-07)");
			llmBlock.add("price", price);
			changed = true;
		}
		if (!root.has("agent")) {
			JsonObject agent = new JsonObject();
			agent.addProperty("maxSteps", 24);
			agent.addProperty("maxHistoryMessages", 40);
			agent.addProperty("autoRespawn", true);
			agent.addProperty("chatPrefix", "[AIBrain]");
			root.add("agent", agent);
			changed = true;
		}
		if (!root.has("research")) {
			JsonObject research = new JsonObject();
			research.addProperty("searxngUrl", "");
			research.addProperty("allowDomains", "minecraft.wiki,wikipedia.org,github.com,raw.githubusercontent.com,modrinth.com,curseforge.com,ftbwiki.org");
			research.addProperty("maxBytes", 200000);
			research.addProperty("timeoutSeconds", 20);
			root.add("research", research);
			changed = true;
		}
		if (!root.has("body")) {
			JsonObject block = new JsonObject();
			block.addProperty("mode", DEFAULT_BODY_MODE);
			block.addProperty("url", DEFAULT_BODY_URL);
			root.add("body", block);
			changed = true;
		}
		// TOK-3: reflexes are configuration; the defaults match the story so an
		// existing config keeps the layer on without a manual edit.
		if (!root.has("reflex")) {
			root.add("reflex", gg.kai.aibrain.reflex.ReflexConfig.defaultJson());
			changed = true;
		}
		if (changed) {
			save();
		}
	}

	public static synchronized void save() {
		if (path == null) {
			return;
		}
		try {
			Files.createDirectories(path.getParent());
			Files.writeString(path, GSON.toJson(root), StandardCharsets.UTF_8);
		} catch (IOException exception) {
			AIBrainMod.LOGGER.error("Could not save {}", path, exception);
		}
	}

	public static Path getPath() {
		return path;
	}

	public static Path getDataDirectory() {
		return FabricLoader.getInstance().getConfigDir().resolve("aibrain");
	}

	public static String profile() {
		return root.has("profile") ? root.get("profile").getAsString() : "strict_survival";
	}

	public static boolean isOperatorProfile() {
		return "operator".equalsIgnoreCase(profile());
	}

	public static JsonObject llm() {
		return root.has("llm") ? root.getAsJsonObject("llm") : new JsonObject();
	}

	private static JsonObject research() {
		return root.has("research") ? root.getAsJsonObject("research") : new JsonObject();
	}

	public static String researchSearxngUrl() {
		return research().has("searxngUrl") ? research().get("searxngUrl").getAsString() : "";
	}

	public static String researchAllowDomains() {
		return research().has("allowDomains") ? research().get("allowDomains").getAsString() : "";
	}

	public static int researchMaxBytes() {
		return research().has("maxBytes") ? research().get("maxBytes").getAsInt() : 20000;
	}

	public static int researchTimeoutSeconds() {
		return research().has("timeoutSeconds") ? research().get("timeoutSeconds").getAsInt() : 20;
	}

	public static String baseUrl() {
		return llm().has("baseUrl") ? llm().get("baseUrl").getAsString() : DEFAULT_BASE_URL;
	}

	public static String model() {
		return llm().has("model") ? llm().get("model").getAsString() : DEFAULT_MODEL;
	}

	public static int maxTokens() {
		return llm().has("maxTokens") ? llm().get("maxTokens").getAsInt() : 4096;
	}

	public static int timeoutSeconds() {
		return llm().has("timeoutSeconds") ? llm().get("timeoutSeconds").getAsInt() : 120;
	}

	public static int maxSteps() {
		JsonObject agent = root.has("agent") ? root.getAsJsonObject("agent") : new JsonObject();
		return agent.has("maxSteps") ? agent.get("maxSteps").getAsInt() : 24;
	}

	public static int maxHistoryMessages() {
		JsonObject agent = root.has("agent") ? root.getAsJsonObject("agent") : new JsonObject();
		return agent.has("maxHistoryMessages") ? agent.get("maxHistoryMessages").getAsInt() : 40;
	}

	public static boolean autoRespawn() {
		JsonObject agent = root.has("agent") ? root.getAsJsonObject("agent") : new JsonObject();
		return !agent.has("autoRespawn") || agent.get("autoRespawn").getAsBoolean();
	}

	private static JsonObject bodyBlock() {
		return root.has("body") ? root.getAsJsonObject("body") : new JsonObject();
	}

	/** TOK-3 reflex block; defaults apply when the file predates the layer. */
	public static JsonObject reflex() {
		return root.has("reflex") ? root.getAsJsonObject("reflex") : new JsonObject();
	}

	/** "local" drives the server-side fake player, "remote" the connector client. */
	public static String bodyMode() {
		return bodyBlock().has("mode") ? bodyBlock().get("mode").getAsString() : DEFAULT_BODY_MODE;
	}

	public static String bodyUrl() {
		return bodyBlock().has("url") ? bodyBlock().get("url").getAsString() : DEFAULT_BODY_URL;
	}

	/** The body the tools drive, rebuilt only when mode or url change. */
	public static synchronized BodyBackend body() {
		boolean remote = "remote".equalsIgnoreCase(bodyMode());
		String key = remote ? "remote|" + bodyUrl() : "local";
		if (body == null || !key.equals(bodyKey)) {
			body = remote
				? new RemoteBody(bodyUrl(), HttpClient.newBuilder().connectTimeout(Duration.ofSeconds(2)).build())
				: new LocalBody();
			bodyKey = key;
		}
		return body;
	}

	public static String apiKey() {
		String key = System.getenv("AIBRAIN_API_KEY");
		if (key == null || key.isBlank()) {
			key = System.getenv("DEEPSEEK_API_KEY");
		}
		if (key == null || key.isBlank()) {
			JsonObject llm = llm();
			if (llm.has("apiKeyEnv")) {
				key = System.getenv(llm.get("apiKeyEnv").getAsString());
			}
		}
		return key == null ? "" : key.trim();
	}
}
