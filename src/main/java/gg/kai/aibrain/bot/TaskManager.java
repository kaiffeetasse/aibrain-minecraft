package gg.kai.aibrain.bot;

import net.minecraft.server.MinecraftServer;

import java.util.ArrayDeque;
import java.util.Deque;

import gg.kai.aibrain.AIBrainMod;

/** Single-threaded task queue for one virtual player. */
public final class TaskManager {
	private static final Deque<BotTask> QUEUE = new ArrayDeque<>();
	private static BotTask current;
	private static BotTask lastFinished;
	private static String lastResult = "no task yet";

	private TaskManager() {
	}

	public static void submit(BotTask task) {
		QUEUE.add(task);
	}

	public static void tick(MinecraftServer server) {
		if (!BotManager.isSpawned()) {
			return;
		}
		AIBrainPlayer bot = BotManager.getBot();
		if (current == null) {
			current = QUEUE.poll();
		}
		if (current == null) {
			return;
		}
		try {
			current.tick(bot);
		} catch (Exception exception) {
			lastResult = "TASK ERROR " + current.status() + ": " + exception;
			AIBrainMod.LOGGER.error("Task failed: {}", current.status(), exception);
			current.cancel(bot);
			current = null;
			return;
		}
		if (current.isDone()) {
			lastFinished = current;
			String payload = current.resultJson();
			lastResult = (current.isFailed() ? "FAIL " : "OK ") + (payload != null ? payload : current.status());
			AIBrainMod.LOGGER.info("Task finished: {} -> {}", current.status(), lastResult);
			current = null;
		}
	}

	public static BotTask lastFinishedTask() {
		return lastFinished;
	}

	public static boolean isBusy() {
		return current != null || !QUEUE.isEmpty();
	}

	public static String currentStatus() {
		return current == null ? "idle" : current.status();
	}

	public static String lastResult() {
		return lastResult;
	}

	/** Drops queued work and cancels the running task, so a remote body is stopped too. */
	public static void clear() {
		QUEUE.clear();
		BotTask running = current;
		current = null;
		if (running != null) {
			try {
				running.cancel(BotManager.getBot());
			} catch (Exception exception) {
				AIBrainMod.LOGGER.warn("Cancel failed for {}", running.status(), exception);
			}
		}
	}

	public static void setLastResult(String result) {
		lastResult = result;
	}
}
