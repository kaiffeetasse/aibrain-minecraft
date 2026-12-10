package gg.kai.aibrain.bot.tasks;

import net.minecraft.core.BlockPos;

import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Deque;
import java.util.List;

import gg.kai.aibrain.AIBrainMod;
import gg.kai.aibrain.bot.AIBrainPlayer;
import gg.kai.aibrain.bot.BotTask;
import gg.kai.aibrain.bot.Navigator;

/**
 * Walks the bot to a goal and keeps trying when the first plan fails.
 *
 * <p>BOT-12: an accepted order ends with OK or with BLOCKED and proof — never
 * with a bare "no path". The {@link Navigator} escalation ladder supplies the
 * first walkable leg (direct, budget retry, waypoints, sideways detour); this
 * task walks it, then asks again from where the body really stands. So a goal
 * that is only reachable over three intermediate points still gets reached.</p>
 */
public final class MoveToTask implements BotTask {
	private static final int MAX_SETTLE_TICKS = 200;
	/**
	 * Fresh plans after a failed walk. Each walk failure is cheap (WalkTask
	 * gives up after ~4 s); the expensive part is the plan, and the ladder
	 * caps nodes. Measured 2026-12-10 16:43: with 3 re-plans the bot covered
	 * only 10 of 200 blocks across a trench field, so the limit was the
	 * counter, not the 10-minute order budget.
	 */
	private static final int MAX_ATTEMPTS = 8;
	/** Legs the ladder may chain before the task reports BLOCKED. */
	private static final int MAX_LEGS = 12;
	/** Time budget for the whole order: 10 minutes at 20 ticks per second. */
	private static final int MAX_TICKS = 12000;

	private final BlockPos goal;
	private final Deque<BlockPos> rest = new ArrayDeque<>();
	private final List<String> strategies = new ArrayList<>(4);
	private BlockPos target;
	private WalkTask walk;
	private boolean done;
	private boolean failed;
	private String result;
	private String reason = "";
	private int attempts;
	private int legs;
	private int ticks;
	private int settleTicks;
	private int stillTicks;
	private double lastY = Double.NaN;

	public MoveToTask(BlockPos goal) {
		this.goal = goal.immutable();
		this.target = this.goal;
	}

	@Override
	public void tick(AIBrainPlayer bot) {
		if (done) {
			return;
		}
		ticks++;
		if (ticks > MAX_TICKS) {
			blocked(bot, "time budget of " + MAX_TICKS / 20 + " s used up");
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
			Navigator.Route route = planLeg(bot, target);
			if (route == null && !target.equals(goal)) {
				// A waypoint the ladder guessed can be the wrong guess: the body
				// stands lower than planned, or the world changed under it. Then
				// the real goal is the target that counts — never the leg.
				// Measured 2026-12-10 16:32: leg to 611,102,588 failed, the
				// re-plan of that same point found "no legal move", and the
				// order ended BLOCKED 191 blocks from a goal it could walk to.
				target = goal;
				rest.clear();
				route = planLeg(bot, goal);
			}
			if (route == null) {
				blocked(bot, "no plan after " + String.join(", ", Navigator.lastTried())
					+ ": " + Navigator.lastFailure());
				return;
			}
			for (String strategy : route.strategies()) {
				if (!strategies.contains(strategy)) {
					strategies.add(strategy);
				}
			}
			rest.clear();
			rest.addAll(route.rest());
			walk = WalkTask.route(route.steps(), route.leg());
			AIBrainMod.LOGGER.info("MoveToTask: leg {} to {} ({} waypoints, {} to dig, strategies {}) from {}",
				legs + 1, route.leg().toShortString(), route.steps().size(), Navigator.digs(route.steps()),
				route.strategies(), bot.blockPosition().toShortString());
		}
		walk.tick(bot);
		if (!walk.isDone()) {
			return;
		}
		if (walk.isFailed() && attempts < MAX_ATTEMPTS) {
			// A path is only valid for the body that planned it. When the
			// walk fails — divergence after a fall, a stuck corner, a
			// creeper's knockback — a fresh plan from the current cell is
			// what a player does, not grinding on dead waypoints. The fresh
			// plan aims at the real goal: the ladder splits it into new legs.
			attempts++;
			AIBrainMod.LOGGER.info("MoveToTask: re-planning {}/{} to {} from {} ({})", attempts,
				MAX_ATTEMPTS, goal.toShortString(), bot.blockPosition().toShortString(), walk.status());
			target = goal;
			rest.clear();
			walk = null;
			resetSettle();
			return;
		}
		if (walk.isFailed()) {
			blocked(bot, walk.status());
			return;
		}
		legs++;
		if (!rest.isEmpty()) {
			if (legs >= MAX_LEGS) {
				blocked(bot, "only " + legs + " of the legs walked, goal still "
					+ String.format("%.0f", Math.sqrt(bot.blockPosition().distSqr(goal))) + " blocks away");
				return;
			}
			target = rest.poll();
			walk = null;
			attempts = 0;
			resetSettle();
			return;
		}
		done = true;
		result = String.format(
			"{\"arrived\":true,\"pos\":[%.1f,%.1f,%.1f],\"goal\":[%d,%d,%d],\"legs\":%d,\"strategies\":%s}",
			bot.getX(), bot.getY(), bot.getZ(), goal.getX(), goal.getY(), goal.getZ(), legs, jsonList());
		AIBrainMod.LOGGER.info("MoveToTask: arrived at {} via {} legs ({})", goal.toShortString(), legs,
			strategies);
	}

	/** One ladder call: strategies collected, legs queued, walk started; null when unusable. */
	private Navigator.Route planLeg(AIBrainPlayer bot, BlockPos wanted) {
		return Navigator.findPersistentWalkRoute(bot.level(), bot, bot.blockPosition(), wanted);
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

	private void resetSettle() {
		settleTicks = 0;
		stillTicks = 0;
		lastY = Double.NaN;
	}

	/**
	 * Gives up with proof: where the body stands, how far the goal still is,
	 * and which strategies were tried. This is the only allowed non-OK ending.
	 */
	private void blocked(AIBrainPlayer bot, String why) {
		BlockPos pos = bot.blockPosition();
		double distance = Math.sqrt(pos.distSqr(goal));
		done = true;
		failed = true;
		reason = why;
		result = String.format(
			"{\"arrived\":false,\"blocked\":true,\"pos\":[%d,%d,%d],\"goal\":[%d,%d,%d],"
				+ "\"distance\":%.1f,\"legs\":%d,\"strategies\":%s,\"error\":\"%s\"}",
			pos.getX(), pos.getY(), pos.getZ(), goal.getX(), goal.getY(), goal.getZ(), distance, legs,
			jsonList(), why.replace("\"", "'"));
		AIBrainMod.LOGGER.warn("MoveToTask BLOCKED at {} for {}: {}", pos.toShortString(),
			goal.toShortString(), why);
	}

	private void fail(String why) {
		done = true;
		failed = true;
		reason = why;
		result = "{\"arrived\":false,\"error\":\"" + why.replace("\"", "'") + "\"}";
		AIBrainMod.LOGGER.warn("MoveToTask: {}", why);
	}

	private String jsonList() {
		StringBuilder out = new StringBuilder("[");
		for (int i = 0; i < strategies.size(); i++) {
			if (i > 0) {
				out.append(',');
			}
			out.append('"').append(strategies.get(i)).append('"');
		}
		return out.append(']').toString();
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
			return "waiting for solid ground to plan to " + target.toShortString();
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
