package gg.kai.aibrain.bot.tasks;

import net.minecraft.core.BlockPos;
import net.minecraft.world.phys.Vec3;

import java.util.List;

import gg.kai.aibrain.AIBrainMod;
import gg.kai.aibrain.bot.AIBrainPlayer;
import gg.kai.aibrain.bot.BotTask;
import gg.kai.aibrain.bot.Navigator;

/** Plans a path with A* and walks it. Fails loudly when no path exists. */
public final class MoveToTask implements BotTask {
	private final BlockPos goal;
	private WalkTask walk;
	private boolean done;
	private boolean failed;
	private String result;
	private String reason = "";

	public MoveToTask(BlockPos goal) {
		this.goal = goal.immutable();
	}

	@Override
	public void tick(AIBrainPlayer bot) {
		if (done) {
			return;
		}
		if (walk == null) {
			List<Vec3> path = Navigator.findPath(bot.level(), bot.blockPosition(), goal);
			if (path == null) {
				done = true;
				failed = true;
				reason = "no path from " + bot.blockPosition().toShortString() + " to " + goal.toShortString();
				result = "{\"arrived\":false,\"error\":\"" + reason + "\"}";
				AIBrainMod.LOGGER.warn("MoveToTask: {}", reason);
				return;
			}
			walk = new WalkTask(path, goal);
			AIBrainMod.LOGGER.info("MoveToTask: planned {} waypoints to {}", path.size(), goal.toShortString());
		}
		walk.tick(bot);
		if (walk.isDone()) {
			done = true;
			failed = walk.isFailed();
			result = walk.resultJson();
			reason = walk.isFailed() ? walk.status() : "";
		}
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
		if (walk == null) {
			return "planning to " + goal.toShortString();
		}
		return walk.status();
	}

	@Override
	public String resultJson() {
		return result;
	}

	@Override
	public void cancel(AIBrainPlayer bot) {
		if (walk != null) {
			walk.cancel(bot);
		}
	}
}
