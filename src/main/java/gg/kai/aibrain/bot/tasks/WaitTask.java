package gg.kai.aibrain.bot.tasks;

import gg.kai.aibrain.bot.AIBrainPlayer;
import gg.kai.aibrain.bot.BotTask;

/**
 * Pure pause. Some world processes only advance with time (crop growth, furnace
 * smelting, mob spawning); the agent has no other legal way to let ticks pass.
 *
 * <p>Measured 2026-12-07 16:59: the agent planted wheat, polled
 * {@code scan_blocks(minecraft:wheat)} every two seconds and was killed by the
 * loop guard ("the same call (scan_blocks) repeated four times without
 * progress") before the crop could grow. A wait task keeps the agent in the
 * ACTING state instead of burning steps on identical observations.
 */
public final class WaitTask implements BotTask {
	/** The agent loop cancels a running task after 120 s; stay clearly below. */
	public static final int MAX_TICKS = 2000;

	private final int ticksWanted;
	private int ticks;
	private boolean done;
	private String result;

	public WaitTask(int ticks) {
		this.ticksWanted = Math.max(1, Math.min(MAX_TICKS, ticks));
	}

	@Override
	public void tick(AIBrainPlayer bot) {
		if (done) {
			return;
		}
		ticks++;
		if (ticks >= ticksWanted) {
			done = true;
			result = "{\"ok\":true,\"waited_ticks\":" + ticks
				+ ",\"waited_seconds\":" + (ticks / 20) + "}";
		}
	}

	@Override
	public boolean isDone() {
		return done;
	}

	@Override
	public String status() {
		return "wait[" + Math.min(ticks, ticksWanted) + "/" + ticksWanted + " ticks]";
	}

	@Override
	public String resultJson() {
		return result;
	}
}
