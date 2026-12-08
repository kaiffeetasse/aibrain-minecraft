package gg.kai.aibrain.bot.tasks;

import com.google.gson.JsonObject;
import net.minecraft.server.level.ServerPlayer;

import gg.kai.aibrain.AIBrainMod;
import gg.kai.aibrain.bot.AIBrainPlayer;
import gg.kai.aibrain.bot.BotTask;

/**
 * Deterministic "stay near player X" (TOK-2 step 5). Re-plans a short path every
 * second instead of following the raw position, so it uses the same A* as every
 * other movement and cannot walk through walls.
 */
public final class FollowTask implements BotTask {
	private final String playerName;
	private final double distance;
	private final int durationTicks;

	private int ticks;
	private int sinceMove;
	private MoveToTask move;
	private boolean done;
	private boolean failed;
	private String error;
	private String result;

	public FollowTask(String playerName, double distance, int durationSeconds) {
		this.playerName = playerName;
		this.distance = Math.max(1.0, Math.min(16.0, distance));
		this.durationTicks = Math.max(20, Math.min(20 * 3600, durationSeconds * 20));
	}

	@Override
	public void tick(AIBrainPlayer bot) {
		if (done) {
			return;
		}
		ticks++;
		if (ticks > durationTicks) {
			finish(true, "followed " + playerName + " for " + (ticks / 20) + " s");
			return;
		}
		ServerPlayer player = bot.level().getServer().getPlayerList().getPlayerByName(playerName);
		if (player == null) {
			finish(false, "player " + playerName + " is not online");
			return;
		}
		if (move != null) {
			move.tick(bot);
			if (move.isDone()) {
				move = null;
			}
			return;
		}
		double gap = Math.sqrt(bot.distanceToSqr(player));
		if (gap <= distance + 2 || ticks - sinceMove < 20) {
			return;
		}
		sinceMove = ticks;
		move = new MoveToTask(player.blockPosition());
	}

	private void finish(boolean ok, String message) {
		done = true;
		failed = !ok;
		error = ok ? null : message;
		JsonObject json = new JsonObject();
		json.addProperty("ok", ok);
		json.addProperty("skill", "follow_player");
		json.addProperty("player", playerName);
		json.addProperty("seconds", ticks / 20);
		json.addProperty("error", message == null ? "" : message);
		json.addProperty("llm_calls", 0);
		result = json.toString();
		AIBrainMod.LOGGER.info("FollowTask {}: {}", ok ? "ok" : "failed", message);
	}

	@Override
	public boolean isDone() {
		return done;
	}

	@Override
	public boolean isFailed() {
		return failed;
	}

	@Override
	public String status() {
		return "follow[" + playerName + (error == null ? "" : ": " + error) + "]";
	}

	@Override
	public String resultJson() {
		return result;
	}

	@Override
	public void cancel(AIBrainPlayer bot) {
		if (move != null) {
			move.cancel(bot);
		}
		if (!done) {
			finish(false, "cancelled");
		}
	}
}
