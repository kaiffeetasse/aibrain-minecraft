package gg.kai.aibrain.bot;

import net.minecraft.server.MinecraftServer;

import java.util.ArrayDeque;
import java.util.Deque;

import gg.kai.aibrain.AIBrainMod;

/** Single-threaded task queue for one virtual player. */
public final class TaskManager {
	/**
	 * How many reflex layers may stack (TOK-3): a fight may interrupt eating,
	 * a third reflex replaces the second instead of piling up further.
	 */
	static final int MAX_REFLEX_DEPTH = 2;

	private static final Deque<BotTask> QUEUE = new ArrayDeque<>();
	/** Tasks a reflex pushed aside; resumed from the top when the reflex ends. */
	private static final Deque<BotTask> SUSPENDED = new ArrayDeque<>();
	private static BotTask current;
	private static BotTask lastFinished;
	private static String lastResult = "no task yet";
	/** Number of reflex tasks currently on the stack (0 = normal work). */
	private static int reflexDepth;
	/** Reflexes started since the server came up; skills report their delta. */
	private static int interruptCount;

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
			// A crashing reflex must not leave the interrupted task stranded.
			if (reflexDepth > 0) {
				reflexDepth--;
				resumeSuspended(bot);
			}
			return;
		}
		if (current.isDone()) {
			finishCurrent(bot);
		}
	}

	/**
	 * Runs {@code reflexTask} in front of the current task (TOK-3). The
	 * interrupted task is paused and pushed on the suspended stack; when the
	 * reflex is done it becomes current again and {@link BotTask#onResume} is
	 * called exactly once. At {@link #MAX_REFLEX_DEPTH} the running reflex is
	 * replaced (cancelled), the level below stays untouched.
	 */
	public static void preempt(BotTask reflexTask, String reason) {
		if (reflexTask == null) {
			return;
		}
		AIBrainPlayer bot = BotManager.isSpawned() ? BotManager.getBot() : null;
		boolean replaceReflex = reflexDepth >= MAX_REFLEX_DEPTH;
		if (current != null) {
			if (replaceReflex) {
				BotTask replaced = current;
				current = null;
				try {
					replaced.cancel(bot);
				} catch (Exception exception) {
					AIBrainMod.LOGGER.warn("Cancel failed for replaced reflex {}", replaced.status(), exception);
				}
				AIBrainMod.LOGGER.info("Reflex replaced {} ({})", replaced.status(), reason);
			} else {
				try {
					current.onPause(bot);
				} catch (Exception exception) {
					AIBrainMod.LOGGER.warn("Pause failed for {}", current.status(), exception);
				}
				SUSPENDED.push(current);
			}
		}
		current = reflexTask;
		interruptCount++;
		if (!replaceReflex) {
			reflexDepth++;
		}
	}

	/** Total reflexes started; a skill subtracts its start value (TOK-3 AC2). */
	public static int interrupts() {
		return interruptCount;
	}

	/** Test seam: install a running task without a server tick (see TaskManagerPreemptTest). */
	public static void installCurrentForTest(BotTask task) {
		current = task;
	}

	/** True while a reflex task owns the tick (TOK-3). */
	public static boolean inReflex() {
		return reflexDepth > 0;
	}

	/**
	 * Completes the current task. Package-private seam so the preempt contract
	 * can be unit-tested without a server.
	 */
	static void finishCurrent(AIBrainPlayer bot) {
		if (current == null) {
			return;
		}
		BotTask finished = current;
		if (reflexDepth > 0) {
			reflexDepth--;
			AIBrainMod.LOGGER.info("Reflex done: {} ({} left)", finished.status(), SUSPENDED.size());
			current = null;
			resumeSuspended(bot);
			return;
		}
		lastFinished = finished;
		String payload = finished.resultJson();
		lastResult = (finished.isFailed() ? "FAIL " : "OK ") + stamp(payload != null ? payload : finished.status());
		AIBrainMod.LOGGER.info("Task finished: {} -> {}", finished.status(), lastResult);
		current = null;
	}

	private static void resumeSuspended(AIBrainPlayer bot) {
		BotTask resume = SUSPENDED.poll();
		if (resume == null) {
			return;
		}
		current = resume;
		try {
			resume.onResume(bot);
		} catch (Exception exception) {
			AIBrainMod.LOGGER.warn("Resume failed for {}", resume.status(), exception);
		}
		AIBrainMod.LOGGER.info("Resume {}", resume.status());
	}

	public static BotTask lastFinishedTask() {
		return lastFinished;
	}

	public static boolean isBusy() {
		return current != null || !QUEUE.isEmpty() || !SUSPENDED.isEmpty();
	}

	public static String currentStatus() {
		return current == null ? "idle" : current.status();
	}

	public static String lastResult() {
		return lastResult;
	}

	/**
	 * Marks a finished payload with the wall-clock time. Without it a stale
	 * "OK" from an earlier run reads exactly like the current one (the 14:56
	 * run compared its own result against a leftover string).
	 */
	private static String stamp(String payload) {
		return java.time.LocalTime.now()
			.format(java.time.format.DateTimeFormatter.ofPattern("HH:mm:ss")) + " " + payload;
	}

	public static BotTask active() {
		return current;
	}

	/**
	 * Drops queued work and cancels the running task, so a remote body is stopped too.
	 *
	 * @return true when there was something to cancel; {@code /aibrain stop} reports
	 *         this instead of the agent state, because a macro skill runs without the
	 *         agent loop (KNOWN_ISSUES #26).
	 */
	public static boolean clear() {
		boolean hadWork = current != null || !QUEUE.isEmpty() || !SUSPENDED.isEmpty();
		QUEUE.clear();
		reflexDepth = 0;
		AIBrainPlayer bot = BotManager.isSpawned() ? BotManager.getBot() : null;
		while (!SUSPENDED.isEmpty()) {
			BotTask suspended = SUSPENDED.pop();
			try {
				suspended.cancel(bot);
			} catch (Exception exception) {
				AIBrainMod.LOGGER.warn("Cancel failed for suspended {}", suspended.status(), exception);
			}
		}
		BotTask running = current;
		current = null;
		if (running != null) {
			try {
				running.cancel(BotManager.isSpawned() ? BotManager.getBot() : bot);
			} catch (Exception exception) {
				AIBrainMod.LOGGER.warn("Cancel failed for {}", running.status(), exception);
			}
			// Keep the status truthful after a cancel: the skill's own JSON is the
			// only result a cancelled run will ever produce.
			String payload = running.resultJson();
			lastResult = "FAIL " + (payload != null ? payload : running.status());
		}
		return hadWork;
	}

	public static void setLastResult(String result) {
		lastResult = result;
	}
}
