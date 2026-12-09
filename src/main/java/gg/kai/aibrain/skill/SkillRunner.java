package gg.kai.aibrain.skill;

import com.google.gson.JsonObject;
import com.google.gson.JsonParser;
import net.minecraft.server.MinecraftServer;

import gg.kai.aibrain.AIBrainMod;
import gg.kai.aibrain.agent.AgentController;
import gg.kai.aibrain.agent.AgentTool;
import gg.kai.aibrain.agent.ToolCallResult;
import gg.kai.aibrain.agent.UsageMeter;
import gg.kai.aibrain.bot.AIBrainPlayer;
import gg.kai.aibrain.bot.BotTask;
import gg.kai.aibrain.bot.TaskManager;
import gg.kai.aibrain.bot.CraftingHelper;
import gg.kai.aibrain.bot.InventoryTools;
import gg.kai.aibrain.guard.Guard;
import gg.kai.aibrain.guard.GuardRules;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.resources.Identifier;
import net.minecraft.world.item.Item;

/**
 * Runs a macro skill without the agent loop (TOK-2 step 1): one JSON in, one JSON
 * out, {@code llm_calls:0} in {@code usage.jsonl}. This is what
 * {@code /aibrain tool <name> <json>} and the benchmark variant {@code skill} use.
 */
public final class SkillRunner {
	private static BotTask task;
	private static String name;
	private static JsonObject args;
	private static long startedMillis;
	private static boolean running;

	private SkillRunner() {
	}

	public static boolean isRunning() {
		return running;
	}

	/** Runs or queues the tool; returns the JSON answer for the command. */
	public static synchronized String start(AgentTool tool, AIBrainPlayer bot, JsonObject arguments) {
		// A reflex task (TOK-3) owns the tick for a moment; the tool still has
		// to be accepted and queued behind it, otherwise every zombie that
		// shows up between two RCON commands turns a skill call into
		// "busy" and the caller waits for a result that will never come
		// (measured 22:16: B7 skill refused, bench hung for 900 s).
		if (running || (TaskManager.isBusy() && !TaskManager.inReflex())) {
			return "{\"ok\":false,\"error\":\"busy: another task is running\"}";
		}
		// QA-2: the deterministic skill path uses the same guard as the agent,
		// otherwise /aibrain tool would be a second, unchecked door.
		GuardRules.Decision guard = Guard.check(tool.name(), arguments, bot);
		if (guard.denied()) {
			return "{\"ok\":false,\"error\":\"" + guard.reason().replace("\"", "'") + "\""
					+ ",\"denied_by\":\"guard\",\"rule\":\"" + guard.rule() + "\"}";
		}
		name = tool.name();
		args = arguments == null ? new JsonObject() : arguments;
		startedMillis = System.currentTimeMillis();
		try {
			ToolCallResult result = tool.call(bot, args);
			if (result.isImmediate()) {
				record(result.json(), 0);
				return result.json();
			}
			task = result.task();
			startedMillis = System.currentTimeMillis();
			running = true;
			TaskManager.submit(task);
			JsonObject ack = new JsonObject();
			ack.addProperty("ok", true);
			ack.addProperty("queued", true);
			ack.addProperty("skill", name);
			ack.addProperty("args", args.toString());
			return ack.toString();
		} catch (Exception exception) {
			record("{\"ok\":false,\"error\":\"" + exception.getMessage().replace("\"", "'") + "\"}", 0);
			return "{\"ok\":false,\"error\":\"" + exception.getMessage().replace("\"", "'") + "\"}";
		}
	}

	/** Test seam: forget the last queued task (see SkillRunnerReflexTest). */
	static void resetForTest() {
		task = null;
		running = false;
	}

	/** Called every server tick: finalises the usage record when the task is done. */
	public static synchronized void tick(MinecraftServer server) {
		if (!running || task == null || !task.isDone()) {
			return;
		}
		BotTask finished = task;
		task = null;
		String json = finished.resultJson();
		if (json == null) {
			json = "{\"ok\":" + !finished.isFailed() + ",\"detail\":\"" + finished.status().replace("\"", "'") + "\"}";
		}
		record(json, System.currentTimeMillis() - startedMillis);
	}

	private static void record(String json, long ms) {
		boolean ok = json != null && !json.contains("\"ok\":false");
		UsageMeter meter = AgentController.telemetry();
		meter.start("skill-" + System.currentTimeMillis(), name, "skill", "skill");
		meter.addSkill(name, args, ok, ms);
		meter.finish(ok ? "OK" : "FAIL", json == null ? "no result" : abbreviate(json));
		running = false;
		AIBrainMod.LOGGER.info("Skill {} {} after {} ms: {}", name, ok ? "ok" : "failed", ms, abbreviate(json));
	}

	private static String abbreviate(String text) {
		return text.length() <= 900 ? text : text.substring(0, 900) + "…";
	}

	/** Parses the command argument; throws with a readable message on bad JSON. */
	public static JsonObject parse(String json) {
		if (json == null || json.isBlank()) {
			return new JsonObject();
		}
		return JsonParser.parseString(json).getAsJsonObject();
	}

	// --- shared world view for /aibrain plan ---------------------------------

	public static RecipePlanner.WorldView worldView(AIBrainPlayer bot) {
		return new RecipePlanner.WorldView() {
			@Override
			public int have(String id) {
				Item item = BuiltInRegistries.ITEM.getOptional(
					Identifier.parse(id.contains(":") ? id : "minecraft:" + id)).orElse(null);
				return item == null ? 0 : InventoryTools.count(bot, item);
			}

			@Override
			public boolean tableNearby() {
				return CraftingHelper.tableNearby(bot, 4);
			}

			@Override
			public java.util.Optional<String> toolFor(String blockId) {
				return HarvestRules.minimumPickaxeForId(blockId);
			}
		};
	}
}
