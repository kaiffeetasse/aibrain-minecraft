package gg.kai.aibrain.reflex;

import net.minecraft.server.MinecraftServer;

import gg.kai.aibrain.AIBrainMod;
import gg.kai.aibrain.bot.AIBrainPlayer;
import gg.kai.aibrain.bot.BotManager;
import gg.kai.aibrain.bot.BotTask;
import gg.kai.aibrain.bot.TaskManager;
import gg.kai.aibrain.bot.tasks.AttackTask;
import gg.kai.aibrain.config.AIBrainConfig;

/**
 * Reflex layer (TOK-3): scans every 5 ticks, lets {@link ReflexPolicy} pick a
 * reflex and preempts the running task. The LLM never decides here — the
 * interruption is logged, the task is resumed by {@link TaskManager}.
 *
 * <p>Registered before {@code TaskManager::tick}, so a fight starts in the same
 * tick the threat is seen and the paused task does not move in between.</p>
 */
public final class ReflexLayer {
	private static final int SCAN_INTERVAL = 5;

	private static ReflexConfig config;
	private static ReflexPolicy.Reflex active = ReflexPolicy.Reflex.NONE;
	private static String activeTarget = "";
	private static long startedMillis;
	private static int cooldown;

	private ReflexLayer() {
	}

	public static void reload() {
		config = null;
	}

	public static void tick(MinecraftServer server) {
		if (!BotManager.isSpawned()) {
			return;
		}
		if (config == null) {
			config = ReflexConfig.from(AIBrainConfig.reflex());
		}
		if (!config.enabled()) {
			return;
		}
		AIBrainPlayer bot = BotManager.getBot();
		if (active != ReflexPolicy.Reflex.NONE && !TaskManager.inReflex()) {
			AIBrainMod.LOGGER.info("Reflex end type={} target={} ms={} hp={}",
				active.name(), activeTarget, System.currentTimeMillis() - startedMillis,
				String.format("%.1f", bot.getHealth()));
			active = ReflexPolicy.Reflex.NONE;
			activeTarget = "";
			cooldown = config.cooldownTicks();
		}
		if (cooldown > 0) {
			cooldown--;
		}
		if (server.getTickCount() % SCAN_INTERVAL != 0) {
			return;
		}
		Situation situation = ThreatScanner.scan(bot, config);
		ReflexPolicy.Decision decision = ReflexPolicy.decide(situation, config, active);
		if (decision.reflex() == ReflexPolicy.Reflex.NONE || decision.reflex() == active) {
			return;
		}
		if (cooldown > 0 && decision.utility() < 0.9) {
			return;
		}
		BotTask task = taskFor(decision);
		if (task == null) {
			return;
		}
		TaskManager.preempt(task, "reflex " + decision.reflex().name().toLowerCase());
		active = decision.reflex();
		activeTarget = decision.target();
		startedMillis = System.currentTimeMillis();
		AIBrainMod.LOGGER.info("Reflex start type={} target={} utility={} reason={} hp={}",
			active.name(), activeTarget, String.format("%.2f", decision.utility()), decision.reason(),
			String.format("%.1f", situation.health()));
	}

	private static BotTask taskFor(ReflexPolicy.Decision decision) {
		return switch (decision.reflex()) {
			case FIGHT -> new AttackTask(decision.target(), true, 1);
			case FLEE -> new FleeTask(config);
			case EAT -> new EatTask();
			// First cut: moving out of fire/water uses the same retreat; a real
			// dry-land search is still open (story TOK-3 step 4).
			case ESCAPE_HAZARD -> new FleeTask(config);
			case NONE -> null;
		};
	}
}
