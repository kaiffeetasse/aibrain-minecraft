package gg.kai.aibrain.guard;

import com.google.gson.JsonArray;
import com.google.gson.JsonObject;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.time.LocalDateTime;
import java.time.format.DateTimeFormatter;
import java.util.ArrayList;
import java.util.List;

import gg.kai.aibrain.AIBrainMod;
import gg.kai.aibrain.bot.AIBrainPlayer;
import gg.kai.aibrain.config.AIBrainConfig;

/**
 * QA-2 runtime: holds the active {@link GuardConfig}, extracts the targets of a
 * tool call, asks {@link GuardRules} and writes one line per refusal to
 * {@code telemetry/guard.jsonl}.
 *
 * <p>Every action path funnels through {@code check(...)}: the agent loop, the
 * deterministic skill runner and {@code /aibrain tool}. A refusal is returned
 * to the model as plain JSON text, so it re-plans instead of hallucinating.
 */
public final class Guard {

	private static final DateTimeFormatter STAMP = DateTimeFormatter.ofPattern("yyyy-MM-dd'T'HH:mm:ss");
	private static volatile GuardConfig current;
	private static volatile long denials;

	private Guard() {
	}

	public static synchronized GuardConfig config() {
		if (current == null) {
			try {
				current = loadFromDisk();
			} catch (Throwable error) {
				// Unit tests run without Fabric's config directory. Defaults fail
				// open for the guard setup itself; they never allow a listed block.
				AIBrainMod.LOGGER.debug("guard config unavailable: {}", error.toString());
				current = GuardConfig.defaults();
			}
		}
		return current;
	}

	public static Path configPath() {
		return AIBrainConfig.getDataDirectory().resolve("guard.json");
	}

	public static Path auditPath() {
		return AIBrainConfig.getDataDirectory().resolve("telemetry").resolve("guard.jsonl");
	}

	private static GuardConfig loadFromDisk() {
		Path path = configPath();
		try {
			if (Files.isRegularFile(path)) {
				return GuardConfig.parse(Files.readString(path, StandardCharsets.UTF_8));
			}
		} catch (Exception exception) {
			AIBrainMod.LOGGER.error("guard.json unreadable, using defaults: {}", exception.toString());
			return GuardConfig.defaults();
		}
		GuardConfig defaults = GuardConfig.defaults();
		try {
			Files.createDirectories(path.getParent());
			Files.writeString(path, new com.google.gson.GsonBuilder().setPrettyPrinting().create()
					.toJson(defaults.toJson()) + "\n", StandardCharsets.UTF_8);
			AIBrainMod.LOGGER.info("guard.json created with defaults at {}", path);
		} catch (IOException exception) {
			AIBrainMod.LOGGER.warn("cannot write {}: {}", path, exception.toString());
		}
		return defaults;
	}

	/** AC1: switch mode at runtime without a restart. */
	public static synchronized String setMode(String mode) {
		GuardConfig config = config();
		String normalized = GuardConfig.normalizeMode(mode);
		current = new GuardConfig(normalized, config.blacklist(), config.whitelist(),
				config.protectedBlocks(), config.regions(), config.perWorld(), config.perBot(), config.panic());
		persist();
		return status();
	}

	/** AC1: re-read the file after an operator edit. */
	public static synchronized String reload() {
		current = loadFromDisk();
		return status();
	}

	/** AC4: the hard stop. Every check denies, the running task is cancelled by the tick. */
	public static synchronized String panic() {
		GuardConfig config = config();
		current = new GuardConfig(config.mode(), config.blacklist(), config.whitelist(),
				config.protectedBlocks(), config.regions(), config.perWorld(), config.perBot(), true);
		persist();
		return "PANIC guard: all actions stopped || " + statusLine();
	}

	public static synchronized String clearPanic() {
		GuardConfig config = config();
		current = new GuardConfig(config.mode(), config.blacklist(), config.whitelist(),
				config.protectedBlocks(), config.regions(), config.perWorld(), config.perBot(), false);
		persist();
		return "GUARD panic cleared || " + statusLine();
	}

	public static boolean isPanic() {
		return config().panic();
	}

	private static synchronized void persist() {
		try {
			Files.createDirectories(configPath().getParent());
			Files.writeString(configPath(), new com.google.gson.GsonBuilder().setPrettyPrinting().create()
					.toJson(current.toJson()) + "\n", StandardCharsets.UTF_8);
		} catch (IOException exception) {
			AIBrainMod.LOGGER.warn("cannot save guard.json: {}", exception.toString());
		}
	}

	/** Checks one tool call. Returns the decision and, on a hit, the audit line. */
	public static GuardRules.Decision check(String tool, JsonObject args, AIBrainPlayer bot) {
		GuardConfig config = config();
		String world = bot == null ? "" : bot.level().dimension().identifier().toString();
		String name = bot == null ? "?" : bot.getGameProfile().name();
		List<GuardRules.Target> targets = targets(tool, args, bot);
		GuardRules.Action action = actionFor(tool);
		GuardRules.Decision decision = GuardRules.evaluate(config, name, world, action, targets);
		if (!"allow".equals(decision.verdict())) {
			denials++;
			audit(config, name, world, tool, decision);
			AIBrainMod.LOGGER.info("Guard {} {} {} ({})", decision.verdict(), tool, decision.target(), decision.rule());
		}
		return decision;
	}

	/**
	 * QA-2 AC4: the panic switch must also stop tasks that the LLM loop does not
	 * own ({@code /aibrain goto}, {@code /aibrain buildbox}, macro skills). One
	 * server tick is the upper bound, so "in under 2 s" holds by construction.
	 */
	public static void tick(net.minecraft.server.MinecraftServer server) {
		if (!isPanic()) {
			return;
		}
		if (!gg.kai.aibrain.bot.TaskManager.isBusy() && !gg.kai.aibrain.agent.AgentController.isBusy()) {
			return;
		}
		gg.kai.aibrain.agent.AgentController.cancel();
		gg.kai.aibrain.bot.TaskManager.setLastResult("FAIL guard: panic — task stopped");
		server.getPlayerList().broadcastSystemMessage(net.minecraft.network.chat.Component
				.literal("[AIBrain] guard panic: task stopped"), false);
		AIBrainMod.LOGGER.warn("Guard panic stopped the running task");
	}

	/** Task text is only checked for the panic switch; blocks are handled per tool call. */
	public static GuardRules.Decision checkTask(String task) {
		if (isPanic()) {
			return new GuardRules.Decision("deny", "panic", "", "panic", "guard panic: task refused");
		}
		return new GuardRules.Decision("allow", "", "", config().mode(), "");
	}

	public static String status() {
		return statusLine();
	}

	private static String statusLine() {
		GuardConfig config = config();
		return "GUARD mode=" + config.mode() + " panic=" + config.panic()
				+ " blacklist=" + config.blacklist().size() + " whitelist=" + config.whitelist().size()
				+ " protected=" + config.protectedBlocks().size() + " regions=" + config.regions().size()
				+ " denials=" + denials;
	}

	// --- target extraction --------------------------------------------------

	static GuardRules.Action actionFor(String tool) {
		return switch (tool) {
			case "place_block", "build_box" -> GuardRules.Action.PLACE;
			case "use_block", "container" -> GuardRules.Action.USE;
			case "attack", "shoot" -> GuardRules.Action.ATTACK;
			case "craft" -> GuardRules.Action.CRAFT;
			default -> GuardRules.Action.BREAK;
		};
	}

	static boolean readsOnly(String tool) {
		return READ_ONLY.contains(tool);
	}

	/**
	 * Blocks the bot placed itself. {@code protected_blocks} protects other
	 * people's builds; without this set the bot locks itself out of the furnace
	 * or chest it just placed (measured 2026-12-10 20:31: craft + place worked,
	 * {@code use_block furnace} was denied, so charcoal-torch could never smelt).
	 * In-memory on purpose: after a server restart the bot is a stranger to its
	 * own old build, which is the conservative direction.
	 */
	private static final java.util.Set<String> OWN_PLACES = java.util.concurrent.ConcurrentHashMap.newKeySet();

	/** Called by {@code BotActions.placeBlock} after a placement really happened. */
	public static void noteOwnPlace(net.minecraft.world.level.Level level, net.minecraft.core.BlockPos pos) {
		noteOwnPlaceAt(level.dimension().identifier().toString(), pos.getX(), pos.getY(), pos.getZ());
	}

	static void noteOwnPlaceAt(String world, int x, int y, int z) {
		OWN_PLACES.add(world + ":" + x + "," + y + "," + z);
	}

	static boolean isOwnPlace(String world, int x, int y, int z) {
		return OWN_PLACES.contains(world + ":" + x + "," + y + "," + z);
	}

	/** Test seam: forget every own placement (a fresh bot has placed nothing). */
	static void clearOwnPlaces() {
		OWN_PLACES.clear();
	}

	/**
	 * Tools that only read: they never touch a block, so a protected block
	 * type must not deny them. Without this, {@code scan_blocks {"block":
	 * "minecraft:furnace"}} was refused as "breaking someone's furnace"
	 * (measured 2026-12-10 20:25).
	 */
	private static final java.util.Set<String> READ_ONLY = java.util.Set.of(
			"get_state", "scan_blocks", "inventory", "find_entities", "locate_biome",
			"guide_search", "guide_read", "list_mods", "list_skills", "recall", "recall_skills",
			"web_search", "fetch_url", "github_file", "chat", "wait", "finish",
			"save_skill", "remember");

	private static List<GuardRules.Target> targets(String tool, JsonObject args, AIBrainPlayer bot) {
		List<GuardRules.Target> targets = new ArrayList<>();
		if (args == null || READ_ONLY.contains(tool)) {
			return targets;
		}
		// 1. Explicit ids in the arguments (item/block/log_type/target).
		for (String key : List.of("block", "item", "log_type", "target")) {
			addId(targets, args, key);
		}
		// 2. Positions: the block that is actually there (mine_block, use_block…).
		if (bot != null && args.has("x") && args.has("y") && args.has("z")) {
			addBlockAt(targets, bot, args.get("x").getAsInt(), args.get("y").getAsInt(), args.get("z").getAsInt());
		}
		if (bot != null && args.has("x1") && args.has("y1") && args.has("z1")) {
			addBlockAt(targets, bot, args.get("x1").getAsInt(), args.get("y1").getAsInt(), args.get("z1").getAsInt());
			if (args.has("x2") && args.has("y2") && args.has("z2")) {
				addBlockAt(targets, bot, args.get("x2").getAsInt(), args.get("y2").getAsInt(), args.get("z2").getAsInt());
			}
		}
		// 3. The item in hand can be the weapon (flint_and_steel, lava bucket).
		if (bot != null && "use_block".equals(tool)) {
			String held = gg.kai.aibrain.bot.InventoryTools.heldItem(bot);
			if (held != null && !held.isBlank()) {
				targets.add(GuardRules.Target.of(held));
			}
		}
		return targets;
	}

	private static void addId(List<GuardRules.Target> targets, JsonObject args, String key) {
		if (!args.has(key) || args.get(key).isJsonNull()) {
			return;
		}
		String value = args.get(key).getAsString().trim();
		// Tags (#minecraft:logs) and natural-language entity names have no id.
		if (value.isEmpty() || value.startsWith("#") || value.contains(" ")) {
			return;
		}
		targets.add(GuardRules.Target.of(value));
	}

	private static void addBlockAt(List<GuardRules.Target> targets, AIBrainPlayer bot, int x, int y, int z) {
		if (isOwnPlace(bot.level().dimension().identifier().toString(), x, y, z)) {
			// The bot placed this block itself: protected_blocks guards other
			// people's builds, not the bot's own furnace or chest.
			return;
		}
		var state = bot.level().getBlockState(new net.minecraft.core.BlockPos(x, y, z));
		String id = net.minecraft.core.registries.BuiltInRegistries.BLOCK.getKey(state.getBlock()).toString();
		targets.add(new GuardRules.Target(id, x, y, z));
	}

	private static void audit(GuardConfig config, String bot, String world, String tool, GuardRules.Decision decision) {
		JsonObject line = new JsonObject();
		line.addProperty("ts", LocalDateTime.now().format(STAMP));
		line.addProperty("bot", bot);
		line.addProperty("world", world);
		line.addProperty("tool", tool);
		line.addProperty("target", decision.target());
		line.addProperty("rule", decision.rule());
		line.addProperty("mode", decision.mode());
		line.addProperty("verdict", decision.verdict());
		try {
			Files.createDirectories(auditPath().getParent());
			Files.writeString(auditPath(), line + "\n", StandardCharsets.UTF_8,
					StandardOpenOption.CREATE, StandardOpenOption.APPEND);
		} catch (IOException exception) {
			AIBrainMod.LOGGER.warn("cannot write guard.jsonl: {}", exception.toString());
		}
	}

	/** Last n audit lines (raw JSON) for {@code /aibrain guard log} and the web card. */
	public static JsonArray recent(int limit) {
		JsonArray array = new JsonArray();
		try {
			if (!Files.isRegularFile(auditPath())) {
				return array;
			}
			List<String> lines = Files.readAllLines(auditPath(), StandardCharsets.UTF_8);
			int from = Math.max(0, lines.size() - limit);
			for (String line : lines.subList(from, lines.size())) {
				if (!line.isBlank()) {
					array.add(com.google.gson.JsonParser.parseString(line));
				}
			}
		} catch (Exception exception) {
			AIBrainMod.LOGGER.warn("cannot read guard.jsonl: {}", exception.toString());
		}
		return array;
	}
}
