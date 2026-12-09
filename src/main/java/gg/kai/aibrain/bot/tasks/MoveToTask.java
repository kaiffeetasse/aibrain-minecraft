package gg.kai.aibrain.bot.tasks;

import net.minecraft.core.BlockPos;

import java.util.List;

import gg.kai.aibrain.AIBrainMod;
import gg.kai.aibrain.bot.AIBrainPlayer;
import gg.kai.aibrain.bot.BotTask;
import gg.kai.aibrain.bot.Navigator;

/** Plans a path with A* and walks it. Fails loudly when no path exists. */
public final class MoveToTask implements BotTask {
	private static final int MAX_SETTLE_TICKS = 200;
	private static final int MAX_ATTEMPTS = 3;

	private final BlockPos goal;
	private WalkTask walk;
	private boolean done;
	private boolean failed;
	private String result;
	private String reason = "";
	private int attempts;
	private int settleTicks;
	private int stillTicks;
	private double lastY = Double.NaN;

	public MoveToTask(BlockPos goal) {
		this.goal = goal.immutable();
	}

	@Override
	public void tick(AIBrainPlayer bot) {
		if (done) {
			return;
		}
		if (walk == null) {
			// A path planned while the body is still falling is wrong: A*
			// starts from the airborne cell and returns waypoints that run
			// across the surface, but the bot lands several blocks lower and
			// can never climb back to them. Measured 2026-12-07 03:53 after
			// `aibrain spawn` (y=146, ground y=134): planned 40 waypoints and
			// got stuck at waypoint 12 "98.5,137.0,-35.5, bot at 98.7,134.0".
			// Wait for solid ground (or a still position, e.g. in water) before
			// planning, so the path starts where the bot really stands.
			if (!settled(bot)) {
				return;
			}
			List<Navigator.Step> path = Navigator.findWalkRoute(bot.level(), bot, bot.blockPosition(), goal);
			if (path == null) {
				fail("no path from " + bot.blockPosition().toShortString() + " to " + goal.toShortString()
				+ ": " + Navigator.lastFailure());
				return;
			}
			walk = WalkTask.route(path, goal);
			AIBrainMod.LOGGER.info("MoveToTask: planned {} waypoints from {} to {}", path.size(),
				bot.blockPosition().toShortString(), goal.toShortString());
		}
		walk.tick(bot);
		if (walk.isDone()) {
			if (walk.isFailed() && attempts < MAX_ATTEMPTS) {
				// A path is only valid for the body that planned it. When the
				// walk fails — divergence after a fall, a stuck corner, a
				// creeper's knockback — a fresh plan from the current cell is
				// what a player does, not grinding on dead waypoints.
				attempts++;
				AIBrainMod.LOGGER.info("MoveToTask: re-planning {}/{} from {} ({})", attempts, MAX_ATTEMPTS,
					bot.blockPosition().toShortString(), walk.status());
				walk = null;
				settleTicks = 0;
				stillTicks = 0;
				lastY = Double.NaN;
				return;
			}
			done = true;
			failed = walk.isFailed();
			result = walk.resultJson();
			reason = walk.isFailed() ? walk.status() : "";
		}
	}

	/** True once the body has stopped moving vertically (landed or floating). */
	private boolean settled(AIBrainPlayer bot) {
		double y = bot.getY();
		// `onGround()` is not enough: after `aibrain spawn` the flag was still
		// true while the body hung at y=146 and the first gravity tick had not
		// run yet (measured 2026-12-07 03:55: "planned 40 waypoints from
		// 98, 146, -32", then stuck at waypoint 12 three blocks above the bot).
		// Only a vertical position that does not change for three ticks proves
		// the body rests somewhere.
		if (!Double.isNaN(lastY) && Math.abs(y - lastY) < 0.005) {
			stillTicks++;
		} else {
			stillTicks = 0;
		}
		lastY = y;
		if (stillTicks >= 3) {
			return true;
		}
		settleTicks++;
		if (settleTicks > MAX_SETTLE_TICKS) {
			fail("not settled after " + settleTicks + " ticks at "
				+ String.format("%.1f,%.1f,%.1f", bot.getX(), y, bot.getZ())
				+ " (falling or stuck in the air), refusing to plan from there");
			return false;
		}
		return false;
	}

	private void fail(String why) {
		done = true;
		failed = true;
		reason = why;
		result = "{\"arrived\":false,\"error\":\"" + why.replace("\"", "'") + "\"}";
		AIBrainMod.LOGGER.warn("MoveToTask: {}", why);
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
			return "waiting for solid ground to plan to " + goal.toShortString();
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
