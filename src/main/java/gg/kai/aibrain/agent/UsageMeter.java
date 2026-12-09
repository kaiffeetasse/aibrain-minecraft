package gg.kai.aibrain.agent;

import com.google.gson.Gson;
import com.google.gson.JsonArray;
import com.google.gson.JsonObject;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.time.LocalDateTime;
import java.time.format.DateTimeFormatter;
import java.util.LinkedHashMap;
import java.util.Locale;
import java.util.Map;

/**
 * The single place that counts LLM work per task (TOK-1).
 *
 * <p>No Minecraft classes on purpose: the unit tests run without a server. One
 * {@code usage.jsonl} line is written per finished task; {@code docs/EXPERIMENTS.md}
 * and WEB-6 read that file, so its schema may only grow compatibly.</p>
 *
 * <p>Prices are configuration, never code: {@code llm.price} in {@code aibrain.json},
 * same shape as the AI-1 tier prices.</p>
 */
public final class UsageMeter {
	public enum Phase { LOOP, TRANSLATE, EXECUTE, REPAIR, VERIFY, DECISION, REFLEX }

	/** USD per one million tokens. */
	public record Price(String currency, double inputHit, double inputMiss, double output) {
		/** DeepSeek peak prices on 2026-12-07 (AI-1); config overrides them. */
		public static final Price DEEPSEEK_DEFAULT = new Price("USD", 0.006, 0.30, 1.20);

		public static Price from(JsonObject llm) {
			if (llm == null || !llm.has("price") || !llm.get("price").isJsonObject()) {
				return DEEPSEEK_DEFAULT;
			}
			JsonObject block = llm.getAsJsonObject("price");
			String currency = block.has("currency") ? block.get("currency").getAsString() : "USD";
			double hit = DEEPSEEK_DEFAULT.inputHit;
			double miss = DEEPSEEK_DEFAULT.inputMiss;
			double output = DEEPSEEK_DEFAULT.output;
			if (block.has("perMillion") && block.get("perMillion").isJsonObject()) {
				JsonObject million = block.getAsJsonObject("perMillion");
				hit = number(million, "inputHit", hit);
				miss = number(million, "inputMiss", miss);
				output = number(million, "output", output);
			}
			return new Price(currency, hit, miss, output);
		}

		public double cost(Usage usage) {
			return (usage.cacheHit() * inputHit + usage.cacheMiss() * inputMiss
				+ usage.completion() * output) / 1e6;
		}

		private static double number(JsonObject json, String key, double fallback) {
			if (!json.has(key) || json.get(key).isJsonNull()) {
				return fallback;
			}
			try {
				return json.get(key).getAsDouble();
			} catch (RuntimeException exception) {
				return fallback;
			}
		}
	}

	private static final Gson GSON = new Gson();
	private static final DateTimeFormatter ISO = DateTimeFormatter.ofPattern("yyyy-MM-dd'T'HH:mm:ss");

	private final Path directory;
	private final String commit;
	/** BIZ-2 AC4: role id at finish time, so experiments per role stay attributable. */
	public static volatile String roleId = "allrounder";
	private Price price;

	private String taskId;
	private String taskText = "";
	private String source = "command";
	private String variant = "A";
	private String benchId;
	private Integer rep;
	private String started;
	private long startedMillis;
	private boolean running;
	private boolean estimatedAny;
	private String model;
	private Totals llm = new Totals();
	private final Map<Phase, Totals> byPhase = new LinkedHashMap<>();
	private Totals decision = new Totals();
	private final Map<String, Integer> toolCalls = new LinkedHashMap<>();
	private JsonArray skills = new JsonArray();
	private JsonArray interrupts = new JsonArray();

	/** Fields set by {@code /aibrain usage tag …} for the next task only. */
	private String pendingBench;
	private Integer pendingRep;
	private String pendingVariant;

	public UsageMeter(Path directory, JsonObject llmConfig, String commit) {
		this.directory = directory;
		this.commit = commit;
		this.price = Price.from(llmConfig);
	}

	public synchronized void setPrice(Price newPrice) {
		this.price = newPrice;
	}

	public synchronized Price price() {
		return price;
	}

	public synchronized boolean isRunning() {
		return running;
	}

	/** Stores benchmark attribution for the next task (TOK-1 step 6). */
	public synchronized void tag(String bench, Integer repetition, String benchmarkVariant) {
		pendingBench = bench;
		pendingRep = repetition;
		pendingVariant = benchmarkVariant;
	}

	public synchronized void start(String newTaskId, String text, String newSource, String newVariant) {
		taskId = newTaskId;
		taskText = text == null ? "" : text;
		source = newSource == null || newSource.isBlank() ? "command" : newSource;
		variant = pendingVariant != null ? pendingVariant
			: (newVariant == null || newVariant.isBlank() ? "A" : newVariant);
		benchId = pendingBench;
		rep = pendingRep;
		pendingBench = null;
		pendingRep = null;
		pendingVariant = null;
		started = LocalDateTime.now().format(ISO);
		startedMillis = System.currentTimeMillis();
		running = true;
		estimatedAny = false;
		model = null;
		llm = new Totals();
		byPhase.clear();
		decision = new Totals();
		toolCalls.clear();
		skills = new JsonArray();
		interrupts = new JsonArray();
	}

	/** Counts one LLM call and returns the log line that AC3's control script sums. */
	public synchronized String addLlm(Phase phase, String usedModel, Usage usage, long latencyMs) {
		if (usage == null) {
			usage = new Usage(0, 0, 0, 0, 0, true);
		}
		double usd = price.cost(usage);
		if (usage.estimated()) {
			estimatedAny = true;
		}
		if (usedModel != null && !usedModel.isBlank()) {
			model = usedModel;
		}
		llm.add(usage, latencyMs, usd);
		byPhase.computeIfAbsent(phase, key -> new Totals()).add(usage, latencyMs, usd);
		// Built by hand: String.format with ten arguments cost ~9 µs per call and
		// would break AC7 (< 1 ms overhead, measured over 10 000 calls).
		return new StringBuilder(160)
			.append("LLM usage task=").append(taskId)
			.append(" phase=").append(phase)
			.append(" model=").append(model)
			.append(" prompt=").append(usage.prompt())
			.append(" completion=").append(usage.completion())
			.append(" hit=").append(usage.cacheHit())
			.append(" miss=").append(usage.cacheMiss())
			.append(" reasoning=").append(usage.reasoning())
			.append(" ms=").append(latencyMs)
			.append(" usd=").append(String.format(Locale.ROOT, "%.6f", usd))
			.toString();
	}

	public synchronized void addDecision(String provider, String usedModel, int inputTokens,
										 long latencyMs, double usd) {
		decision.calls++;
		decision.prompt += inputTokens;
		decision.latencyMs += latencyMs;
		decision.usd += usd;
		if (usedModel != null && !usedModel.isBlank()) {
			model = usedModel;
		}
	}

	public synchronized void addSkill(String name, JsonObject args, boolean ok, long ms) {
		JsonObject skill = new JsonObject();
		skill.addProperty("name", name);
		skill.addProperty("ok", ok);
		skill.addProperty("ms", ms);
		if (args != null) {
			skill.add("args", args);
		}
		skills.add(skill);
	}

	public synchronized void addToolCall(String name) {
		toolCalls.merge(name, 1, Integer::sum);
	}

	public synchronized void addInterrupt(String reflex) {
		interrupts.add(reflex);
	}

	/** Writes one {@code usage.jsonl} line for the current task. */
	public synchronized JsonObject finish(String outcome, String detail) {
		if (!running || taskId == null) {
			return null;
		}
		running = false;
		long durationMs = Math.max(0, System.currentTimeMillis() - startedMillis);
		JsonObject record = new JsonObject();
		record.addProperty("schema", "aibrain.usage/1");
		record.addProperty("task_id", taskId);
		record.addProperty("task", taskText);
		record.addProperty("source", source);
		record.addProperty("variant", variant);
		if (benchId != null) {
			record.addProperty("bench_id", benchId);
		}
		if (rep != null) {
			record.addProperty("rep", rep);
		}
		record.addProperty("started", started);
		record.addProperty("ended", LocalDateTime.now().format(ISO));
		record.addProperty("duration_ms", durationMs);
		record.addProperty("outcome", outcome);
		record.addProperty("detail", detail == null ? "" : detail);
		record.add("llm", llm.toJson(estimatedAny));
		JsonObject phases = new JsonObject();
		for (Map.Entry<Phase, Totals> entry : byPhase.entrySet()) {
			phases.add(entry.getKey().name(), entry.getValue().toJson(estimatedAny));
		}
		record.add("by_phase", phases);
		JsonObject decisionJson = new JsonObject();
		decisionJson.addProperty("calls", decision.calls);
		decisionJson.addProperty("input_tokens", decision.prompt);
		decisionJson.addProperty("usd", round(decision.usd));
		decisionJson.addProperty("latencyMs", decision.latencyMs);
		record.add("decision", decisionJson);
		JsonObject tools = new JsonObject();
		int toolTotal = 0;
		JsonObject byName = new JsonObject();
		for (Map.Entry<String, Integer> entry : toolCalls.entrySet()) {
			byName.addProperty(entry.getKey(), entry.getValue());
			toolTotal += entry.getValue();
		}
		tools.addProperty("total", toolTotal);
		tools.add("by_name", byName);
		record.add("tool_calls", tools);
		record.add("skills", skills);
		record.add("interrupts", interrupts);
		record.addProperty("role", roleId == null ? "allrounder" : roleId);
		record.addProperty("model", model == null ? "unknown" : model);
		record.addProperty("commit", commit == null ? "unknown" : commit);
		append(record);
		return record;
	}

	public synchronized JsonObject live() {
		JsonObject json = new JsonObject();
		json.addProperty("schema", "aibrain.usage.live/1");
		json.addProperty("task_id", taskId == null ? "" : taskId);
		json.addProperty("running", running);
		json.addProperty("calls", llm.calls);
		json.addProperty("prompt", llm.prompt);
		json.addProperty("completion", llm.completion);
		json.addProperty("cacheHit", llm.cacheHit);
		json.addProperty("cacheMiss", llm.cacheMiss);
		json.addProperty("usd", round(llm.usd));
		json.addProperty("estimated", estimatedAny);
		json.addProperty("duration_ms", running ? System.currentTimeMillis() - startedMillis : 0);
		return json;
	}

	private void append(JsonObject record) {
		if (directory == null) {
			return;
		}
		try {
			Files.createDirectories(directory);
			Files.writeString(directory.resolve("usage.jsonl"), GSON.toJson(record) + "\n",
				StandardCharsets.UTF_8, StandardOpenOption.CREATE, StandardOpenOption.APPEND);
		} catch (IOException exception) {
			// Telemetry must never take the agent down.
			System.err.println("aibrain: cannot write usage.jsonl: " + exception);
		}
	}

	/** Last written line, or {@code null} when the file is missing or empty. */
	public static String lastLine(Path file) {
		if (file == null || !Files.isRegularFile(file)) {
			return null;
		}
		try {
			var lines = Files.readAllLines(file, StandardCharsets.UTF_8);
			for (int index = lines.size() - 1; index >= 0; index--) {
				if (!lines.get(index).isBlank()) {
					return lines.get(index);
				}
			}
		} catch (IOException exception) {
			return null;
		}
		return null;
	}

	private static double round(double value) {
		return Math.round(value * 1e9) / 1e9;
	}

	private static final class Totals {
		int calls;
		long prompt;
		long completion;
		long cacheHit;
		long cacheMiss;
		long reasoning;
		long latencyMs;
		double usd;

		void add(Usage usage, long latency, double cost) {
			calls++;
			prompt += usage.prompt();
			completion += usage.completion();
			cacheHit += usage.cacheHit();
			cacheMiss += usage.cacheMiss();
			reasoning += usage.reasoning();
			latencyMs += latency;
			usd += cost;
		}

		JsonObject toJson(boolean estimated) {
			JsonObject json = new JsonObject();
			json.addProperty("calls", calls);
			json.addProperty("prompt", prompt);
			json.addProperty("completion", completion);
			json.addProperty("cacheHit", cacheHit);
			json.addProperty("cacheMiss", cacheMiss);
			json.addProperty("reasoning", reasoning);
			json.addProperty("usd", round(usd));
			json.addProperty("latencyMs", latencyMs);
			json.addProperty("estimated", estimated);
			return json;
		}
	}
}
