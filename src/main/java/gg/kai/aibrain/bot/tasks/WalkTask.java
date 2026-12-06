package gg.kai.aibrain.bot.tasks;

import net.minecraft.core.BlockPos;
import net.minecraft.world.phys.Vec3;

import java.util.ArrayList;
import java.util.List;

import gg.kai.aibrain.AIBrainMod;
import gg.kai.aibrain.bot.AIBrainPlayer;
import gg.kai.aibrain.bot.BlockBreaker;
import gg.kai.aibrain.bot.BotActions;
import gg.kai.aibrain.bot.BotTask;
import gg.kai.aibrain.bot.Navigator;

/**
 * Follows a precomputed path one waypoint at a time.
 *
 * <p>Speed is ~5.6 blocks/second, the same as a sprinting player, and each
 * step is collision-checked by {@link BotActions#stepToward}. If the bot stops
 * making progress the task fails loudly instead of hanging forever.</p>
 *
 * <p>A step with blocks to dig is not entered until those blocks are gone: the
 * bot stands on the previous step and breaks them one by one with
 * {@link BlockBreaker} (head first, then feet). The stuck guard pauses while
 * it digs; each block has its own time limit.</p>
 */
public final class WalkTask implements BotTask {
	private static final double SPEED = 0.28;
	private static final double ARRIVE = 0.6;
	private static final int DIG_TICKS = 300;

	private final List<Navigator.Step> steps;
	private final List<Vec3> path;
	private final BlockPos goal;
	private final int timeoutTicks;
	private final BlockBreaker breaker = new BlockBreaker();
	/** Highest step index whose dig blocks are cleared; steps up to it may be entered. */
	private int clearedUpTo;
	private int digBlock;
	private BlockPos digging;
	private int digTicks;
	private int dug;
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

	/** Walk-only path: every waypoint becomes a step without blocks to dig. */
	public WalkTask(List<Vec3> path, BlockPos goal) {
		this(toSteps(path), path, goal);
	}

	/**
	 * Route that may dig. A factory instead of a constructor: a
	 * {@code WalkTask(List<Step>, BlockPos)} would erase to the same signature
	 * as the waypoint constructor.
	 */
	public static WalkTask route(List<Navigator.Step> route, BlockPos goal) {
		List<Vec3> waypoints = new ArrayList<>(route.size());
		for (Navigator.Step step : route) {
			waypoints.add(step.waypoint());
		}
		return new WalkTask(route, waypoints, goal);
	}

	private WalkTask(List<Navigator.Step> steps, List<Vec3> path, BlockPos goal) {
		this.steps = List.copyOf(steps);
		this.path = path;
		this.goal = goal;
		int digBlocks = 0;
		for (Navigator.Step step : steps) {
			digBlocks += step.dig().size();
		}
		this.timeoutTicks = 80 + path.size() * 16 + digBlocks * DIG_TICKS;
	}

	private static List<Navigator.Step> toSteps(List<Vec3> path) {
		List<Navigator.Step> steps = new ArrayList<>(path.size());
		for (Vec3 waypoint : path) {
			steps.add(new Navigator.Step(BlockPos.containing(waypoint), List.of()));
		}
		return steps;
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
			if (digPending()) {
				break;
			}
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

		if (digPending()) {
			// Stand on the previous step and break the way open. The bot does not
			// move while it digs, so the stuck guard pauses.
			dig(bot);
			stuckTicks = 0;
			lastX = bot.getX();
			lastY = bot.getY();
			lastZ = bot.getZ();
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

	/** The next step still has blocks to break before the bot may enter it. */
	private boolean digPending() {
		return index > clearedUpTo && index < steps.size() && !steps.get(index).dig().isEmpty();
	}

	/** Advances the dig of the next step by one tick; marks it cleared once every block is gone. */
	private void dig(AIBrainPlayer bot) {
		List<BlockPos> blocks = steps.get(index).dig();
		while (digBlock < blocks.size()) {
			BlockPos block = blocks.get(digBlock);
			if (digging == null) {
				if (BotActions.isPassable(bot.level(), block)) {
					digBlock++;
					continue;
				}
				digging = block;
				digTicks = 0;
				BotActions.lookAt(bot, Vec3.atCenterOf(block));
				if (!breaker.start(bot, block)) {
					digging = null;
					fail("cannot dig " + coords(block) + ": " + breaker.error());
					return;
				}
			}
			digTicks++;
			if (digTicks > DIG_TICKS) {
				breaker.cancel(bot);
				digging = null;
				fail("dig timeout at " + coords(block));
				return;
			}
			boolean gone = breaker.tick(bot);
			if (breaker.isFailed()) {
				digging = null;
				fail("cannot dig " + coords(block) + ": " + breaker.error());
				return;
			}
			if (!gone) {
				return;
			}
			dug++;
			digging = null;
			digBlock++;
			return;
		}
		// Sand or gravel can fall into a freshly dug cell: start over until both
		// cells stay open. The overall timeout bounds a tall falling column.
		for (BlockPos block : blocks) {
			if (!BotActions.isPassable(bot.level(), block)) {
				digBlock = 0;
				return;
			}
		}
		digBlock = 0;
		clearedUpTo = index;
	}

	private static String coords(BlockPos pos) {
		return pos.getX() + "," + pos.getY() + "," + pos.getZ();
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
		result = String.format("{\"arrived\":true,\"pos\":[%.1f,%.1f,%.1f],\"goal\":[%d,%d,%d],\"ticks\":%d,\"dug\":%d}",
			bot.getX(), bot.getY(), bot.getZ(), goal.getX(), goal.getY(), goal.getZ(), ticks, dug);
		AIBrainMod.LOGGER.info("WalkTask arrived at {} in {} ticks", bot.blockPosition().toShortString(), ticks);
	}

	private void fail(String why) {
		done = true;
		failed = true;
		reason = why;
		result = "{\"arrived\":false,\"error\":\"" + why.replace("\"", "'") + "\",\"dug\":" + dug + "}";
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
		String detail = !reason.isBlank() ? ": " + reason
			: digging != null ? " digging " + coords(digging) : "";
		return "walk[" + Math.min(index, path.size()) + "/" + path.size() + detail + "]";
	}

	@Override
	public void cancel(AIBrainPlayer bot) {
		if (digging != null && bot != null) {
			breaker.cancel(bot);
			digging = null;
		}
		done = true;
	}

	@Override
	public String resultJson() {
		return result;
	}
}
