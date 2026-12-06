package gg.kai.aibrain.bot.tasks;

import net.minecraft.core.BlockPos;
import net.minecraft.world.phys.Vec3;

import java.util.List;

import gg.kai.aibrain.AIBrainMod;
import gg.kai.aibrain.bot.AIBrainPlayer;
import gg.kai.aibrain.bot.BotActions;
import gg.kai.aibrain.bot.BotTask;

/**
 * Follows a precomputed path one waypoint at a time.
 *
 * <p>Speed is ~5.6 blocks/second, the same as a sprinting player, and each
 * step is collision-checked by {@link BotActions#stepToward}. If the bot stops
 * making progress the task fails loudly instead of hanging forever.</p>
 */
public final class WalkTask implements BotTask {
	private static final double SPEED = 0.28;
	private static final double ARRIVE = 0.6;

	private final List<Vec3> path;
	private final BlockPos goal;
	private final int timeoutTicks;
	private int index;
	private int ticks;
	private int stuckTicks;
	private double lastX;
	private double lastY;
	private double lastZ;
	private boolean done;
	private boolean failed;
	private String reason = "";
	private String result = "";

	public WalkTask(List<Vec3> path, BlockPos goal) {
		this.path = path;
		this.goal = goal;
		this.timeoutTicks = 80 + path.size() * 16;
	}

	@Override
	public void tick(AIBrainPlayer bot) {
		if (done) {
			return;
		}
		ticks++;
		if (ticks > timeoutTicks) {
			fail("timeout after " + ticks + " ticks at waypoint " + index + "/" + path.size());
			return;
		}
		if (ticks == 1) {
			lastX = bot.getX();
			lastY = bot.getY();
			lastZ = bot.getZ();
		}

		while (index < path.size()) {
			Vec3 waypoint = path.get(index);
			double dx = waypoint.x - bot.getX();
			double dz = waypoint.z - bot.getZ();
			double dy = waypoint.y - bot.getY();
			if (Math.sqrt(dx * dx + dz * dz) <= ARRIVE && Math.abs(dy) <= 1.2) {
				index++;
			} else {
				break;
			}
		}
		if (index >= path.size()) {
			finish(bot);
			return;
		}

		boolean stepped = BotActions.stepToward(bot, path.get(index), SPEED);
		if (stepped && index < path.size() - 1) {
			index++;
		}

		double moved = Math.sqrt(Math.pow(bot.getX() - lastX, 2)
			+ Math.pow(bot.getY() - lastY, 2) + Math.pow(bot.getZ() - lastZ, 2));
		if (moved < 0.01) {
			stuckTicks++;
		} else {
			stuckTicks = 0;
		}
		lastX = bot.getX();
		lastY = bot.getY();
		lastZ = bot.getZ();
		if (stuckTicks > 80) {
			fail("stuck at " + bot.blockPosition().toShortString() + " heading to waypoint " + index);
		}
	}

	private void finish(AIBrainPlayer bot) {
		// Distance to the centre of the goal block, measured on the real
		// position instead of the floored block position: flooring turned a
		// diagonal offset of two blocks into "2.0" and every value below it
		// into a claimed arrival. Standing on the goal block is <= 0.71.
		double dx = bot.getX() - (goal.getX() + 0.5);
		double dz = bot.getZ() - (goal.getZ() + 0.5);
		double horizontal = Math.sqrt(dx * dx + dz * dz);
		double vertical = Math.abs(bot.getY() - goal.getY());
		if (horizontal > 1.0 || vertical > 1.0) {
			// A collapsed path must never be reported as an arrival.
			fail(String.format("stopped %.1f blocks away (%.1f vertical) from the goal at %s",
				horizontal, vertical, bot.blockPosition().toShortString()));
			return;
		}
		done = true;
		result = String.format("{\"arrived\":true,\"pos\":[%.1f,%.1f,%.1f],\"goal\":[%d,%d,%d],\"ticks\":%d}",
			bot.getX(), bot.getY(), bot.getZ(), goal.getX(), goal.getY(), goal.getZ(), ticks);
		AIBrainMod.LOGGER.info("WalkTask arrived at {} in {} ticks", bot.blockPosition().toShortString(), ticks);
	}

	private void fail(String why) {
		done = true;
		failed = true;
		reason = why;
		result = "{\"arrived\":false,\"error\":\"" + why.replace("\"", "'") + "\"}";
		AIBrainMod.LOGGER.warn("WalkTask failed: {}", why);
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
		return "walk[" + Math.min(index, path.size()) + "/" + path.size() + (reason.isBlank() ? "" : ": " + reason) + "]";
	}

	@Override
	public String resultJson() {
		return result;
	}
}
