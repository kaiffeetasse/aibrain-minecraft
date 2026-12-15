package gg.kai.aibrain.bot.tasks;

import net.minecraft.core.BlockPos;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.entity.item.FallingBlockEntity;
import net.minecraft.world.phys.AABB;
import net.minecraft.world.phys.Vec3;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

import gg.kai.aibrain.AIBrainMod;
import gg.kai.aibrain.bot.AIBrainPlayer;
import gg.kai.aibrain.bot.BlockBreaker;
import gg.kai.aibrain.bot.BotActions;
import gg.kai.aibrain.bot.BotTask;
import gg.kai.aibrain.bot.NavTerrain;
import gg.kai.aibrain.bot.Navigator;
import gg.kai.aibrain.util.ReachRule;

/**
 * Follows a precomputed path one waypoint at a time.
 *
 * <p>Speed is ~5.6 blocks/second, the same as a sprinting player, and each
 * step is collision-checked by {@link BotActions#stepToward}. If the bot stops
 * making progress the task fails loudly instead of hanging forever.</p>
 *
 * <p>A step with blocks to dig is not entered until those blocks are gone: the
 * bot stands on the previous step and breaks them one by one with
 * {@link BlockBreaker} in the planned order. The stuck guard pauses while
 * it digs; each block has its own time limit. After the last block the bot
 * waits for falling blocks to settle and checks the cells again before it
 * steps in.</p>
 */
public final class WalkTask implements BotTask {
	private static final double SPEED = 0.28;
	/** A dig cell always gets at least this many ticks, even for soft blocks. */
	private static final int MIN_DIG_TICKS = 300;
	/**
	 * Upper bound per dig cell. Hand-mining costs 5 s per hardness point, so
	 * coal ore (hardness 3) needs exactly 300 ticks — the old flat 300 tick
	 * budget timed out on the last tick and left the bot trapped in a 1x2
	 * shaft whose only way out was that ore (measured 2026-12-08, B1 rep 1).
	 */
	private static final int MAX_DIG_TICKS = 800;
	/**
	 * Gravel starts to fall about 2 ticks after its support breaks and needs
	 * 7-10 ticks to land, so a check in the tick of the last break sees an
	 * open cell that is about to fill.
	 */
	private static final int SETTLE_TICKS = 12;
	/** How far above a dug cell a falling block entity still counts as incoming. */
	private static final int FALL_SCAN = 16;
	/**
	 * The last waypoint is the goal cell itself, not a point on the way. The
	 * shared {@link ReachRule#HORIZONTAL} of 0.6 lets the body stop up to 0.6
	 * short, which is fine while walking but decides the cell: measured
	 * 2026-12-06, shelter-night ended at z=-31.06 (door cell) instead of
	 * -31.5..-32 (middle cell) and the shelter check failed with "walls 1/4".
	 */
	private static final double FINAL_ARRIVE = 0.25;
	/** Extra ticks spent centring on the last waypoint before the walk fails. */
	private static final int CENTRE_TICKS = 20;

	private final List<Navigator.Step> steps;
	private final List<Vec3> path;
	private final BlockPos goal;
	private final int timeoutTicks;
	private final BlockBreaker breaker = new BlockBreaker();
	/** Highest step index whose dig blocks are cleared; steps up to it may be entered. */
	private int clearedUpTo;
	private int digBlock;
	private BlockPos digging;
	/** Ticks spent per dig cell of the current step; re-digging a refilled cell uses the same budget. */
	private final Map<BlockPos, Integer> digSpent = new HashMap<>();
	private int settleTicks;
	private int dug;
	private int index;
	private int ticks;
	private int centreTicks;
	private int stuckTicks;
	private int refusedSteps;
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
		int digSteps = 0;
		for (Navigator.Step step : steps) {
			digBlocks += step.dig().size();
			digSteps += step.dig().isEmpty() ? 0 : 1;
		}
		this.timeoutTicks = 80 + path.size() * 16 + digBlocks * MAX_DIG_TICKS + digSteps * SETTLE_TICKS;
	}

	/**
	 * Ticks one dig cell may take, from its hardness. Hand-mining costs 5 s per
	 * hardness point, i.e. {@code hardness * 100} ticks; the budget adds a
	 * second of margin and a floor for blocks that break instantly. Pure so the
	 * rule is unit-tested.
	 */
	static int digBudget(double hardness) {
		if (hardness < 0) {
			// Unbreakable (bedrock, barrier): never wait for it.
			return 40;
		}
		long needed = (long) Math.ceil(hardness * 100) + 20;
		return (int) Math.min(MAX_DIG_TICKS, Math.max(MIN_DIG_TICKS, needed));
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
			if (digPending()) {
				break;
			}
			if (reached(index, bot)) {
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

		// The body can leave the planned path: a hole in the floor drops it
		// several blocks, knockback shoves it aside. WalkTask then keeps
		// steering towards a waypoint it can never touch again — measured
		// 2026-12-07 03:56: "stuck at 98,134,-36 ... next waypoint
		// 98.5,137.0,-35.5" after 117 pointless ticks, while a fresh plan
		// from that hole reached the same goal in 102 ticks. Report the
		// divergence immediately so the planner can re-plan from here.
		//
		// Only a body BELOW the waypoint is a divergence. Standing ABOVE an
		// upcoming waypoint is normal: a path that steps off a ledge names
		// the lower cell while the body is still on top of it. The first
		// version compared |next.y - bot.getY()| > 1.5 and therefore killed
		// every 2-block drop — measured 2026-12-07 05:10:42, path from
		// 98,146,-32 to 98,141,-37, waypoint 3 at y=145, body at y=147,
		// three re-plans inside one tick, all rejected before a single step.
		Vec3 next = path.get(index);
		double below = next.y - bot.getY();
		if (below > 1.5 && bot.getDeltaMovement().y < -0.05 && !bot.onGround()) {
			// F-186: a real fall passes a waypoint's ±0.35 window between
			// ticks (measured on t264 2026-12-15: 34-block drop into water,
			// WalkTask failed "body 2.0 blocks below it" five ticks into a
			// legal shaft). Falling past waypoints in the same column is
			// following the plan, not leaving it — skip them and let the
			// divergence check judge the next waypoint below the body.
			while (index < path.size() - 1) {
				Vec3 w = path.get(index);
				double horiz = Math.hypot(w.x - bot.getX(), w.z - bot.getZ());
				if (w.y <= bot.getY() + ReachRule.VERTICAL || horiz > 2.5) {
					break;
				}
				index++;
			}
			next = path.get(index);
			below = next.y - bot.getY();
		}
		if (below > 1.5) {
			fail(String.format("left the planned path: waypoint %d at %.1f,%.1f,%.1f, body %.1f blocks below it",
				index, next.x, next.y, next.z, below));
			return;
		}

		// Drowning guard: a path may cross water, the body must not sink with it.
		// Measured 2026-12-09 10:58: crossing a river dropped air to zero while
		// every reflex attempt still walked forward; the bot drowned at 0.5 HP.
		if (bot.isInWater() && bot.getAirSupply() < 220) {
			net.minecraft.world.phys.Vec3 motion = bot.getDeltaMovement();
			bot.setDeltaMovement(motion.x, 0.22, motion.z);
		}

		boolean stepped = BotActions.stepToward(bot, next, SPEED);
		if (!stepped) {
			refusedSteps++;
		}
		// A waypoint is consumed only when the body is really there. The old
		// version advanced the index on every successful step, so a body that
		// stopped one block short still walked off the list.
		// F-186: reached() itself is that test — gating on `stepped` wedged
		// the walk when the body stood exactly on the waypoint but
		// stepToward refused the zero-length step (measured on t264:
		// "stuck heading to waypoint 1" with the bot at its centre, 84 ticks).
		if (index < path.size() - 1 && reached(index, bot)) {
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

	/**
	 * Reached test per waypoint: intermediate waypoints keep the loose
	 * tolerance (stopping 0.5 early there only means "keep walking"), the
	 * final one is the goal cell and needs the body near its centre.
	 */
	private boolean reached(int at, AIBrainPlayer bot) {
		Vec3 waypoint = path.get(at);
		if (at == path.size() - 1) {
			double dx = waypoint.x - bot.getX();
			double dz = waypoint.z - bot.getZ();
			return Math.sqrt(dx * dx + dz * dz) <= FINAL_ARRIVE
				&& Math.abs(waypoint.y - bot.getY()) <= ReachRule.VERTICAL;
		}
		return ReachRule.isReached(waypoint.x, waypoint.y, waypoint.z,
			bot.getX(), bot.getY(), bot.getZ());
	}

	/**
	 * True when the body stands in the goal cell: same column and at most one
	 * block off in height. Loader-independent so the rule can be unit-tested.
	 */
	static boolean inGoalCell(double x, double y, double z, BlockPos goal) {
		return Math.floor(x) == goal.getX()
			&& Math.floor(z) == goal.getZ()
			&& Math.abs(y - goal.getY()) <= 1.0;
	}

	/**
	 * Advances the dig of the next step by one tick. Once every cell is open it
	 * waits {@link #SETTLE_TICKS}, then checks again: lava fails the walk, an
	 * incoming falling block makes it wait, a refilled cell is dug again within
	 * that cell's budget. Only then is the step marked cleared.
	 */
	private void dig(AIBrainPlayer bot) {
		ServerLevel level = bot.level();
		Navigator.Step step = steps.get(index);
		List<BlockPos> blocks = step.dig();
		while (digBlock < blocks.size()) {
			BlockPos block = blocks.get(digBlock);
			if (digging == null) {
				if (BotActions.isPassable(level, block)) {
					digBlock++;
					continue;
				}
				digging = block;
				BotActions.lookAt(bot, Vec3.atCenterOf(block));
				if (!breaker.start(bot, block)) {
					digging = null;
					fail("cannot dig " + coords(block) + ": " + breaker.error());
					return;
				}
			}
			if (digSpent.merge(block, 1, Integer::sum) > digBudget(level.getBlockState(block).getDestroySpeed(level, block))) {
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
			settleTicks = 0;
			return;
		}

		if (settleTicks < SETTLE_TICKS) {
			settleTicks++;
			return;
		}
		Set<BlockPos> cells = new LinkedHashSet<>();
		cells.add(step.feet());
		cells.add(step.feet().above());
		cells.addAll(blocks);
		NavTerrain terrain = NavTerrain.of(level, null);
		for (BlockPos cell : cells) {
			// Lava from the side flows into an opened cell; dangerous() covers lava.
			if (terrain.dangerous(cell) || terrain.lava(cell)) {
				fail("lava at " + coords(cell));
				return;
			}
		}
		for (BlockPos cell : cells) {
			AABB column = new AABB(cell.getX(), cell.getY(), cell.getZ(),
				cell.getX() + 1, cell.getY() + FALL_SCAN, cell.getZ() + 1);
			if (!level.getEntitiesOfClass(FallingBlockEntity.class, column).isEmpty()) {
				settleTicks = 0;
				return;
			}
		}
		for (BlockPos block : blocks) {
			if (!BotActions.isPassable(level, block)) {
				// Refilled by a falling block: dig the step again.
				digBlock = 0;
				return;
			}
		}
		digBlock = 0;
		settleTicks = 0;
		digSpent.clear();
		clearedUpTo = index;
	}

	private static int floor(double value) {
		return (int) Math.floor(value);
	}

	private static String coords(BlockPos pos) {
		return pos.getX() + "," + pos.getY() + "," + pos.getZ();
	}

	private void finish(AIBrainPlayer bot) {
		// The path list is used up, but "used up" is not "there": the last
		// waypoint may still be half a cell away. Step onto its centre for at
		// most CENTRE_TICKS ticks, then report the real cell instead of a
		// claimed arrival in the neighbouring one.
		if (!inGoalCell(bot.getX(), bot.getY(), bot.getZ(), goal)) {
			if (centreTicks++ < CENTRE_TICKS && !path.isEmpty()) {
				BotActions.stepToward(bot, path.get(path.size() - 1), SPEED);
				return;
			}
			fail(String.format("stopped in cell %d,%d,%d next to the goal %d,%d,%d",
				floor(bot.getX()), floor(bot.getY()), floor(bot.getZ()),
				goal.getX(), goal.getY(), goal.getZ()));
			return;
		}
		// Distance to the centre of the goal block, measured on the real
		// position instead of the floored block position: flooring turned a
		// diagonal offset of two blocks into "2.0" and every value below it
		// into a claimed arrival. Standing on the goal block is <= 0.71.
		//
		// The vertical part is strict: "arrived" at 119,133,-10 for goal
		// 118,134,-10 (2026-12-07 06:23:53) was one block BELOW the goal and
		// 0.6 aside — the agent then planned from a cell it never occupied.
		double dx = bot.getX() - (goal.getX() + 0.5);
		double dz = bot.getZ() - (goal.getZ() + 0.5);
		double horizontal = Math.sqrt(dx * dx + dz * dz);
		double vertical = Math.abs(bot.getY() - goal.getY());
		if (horizontal > 1.0 || vertical > ReachRule.VERTICAL) {
			// A collapsed path must never be reported as an arrival.
			fail(String.format("stopped %.1f blocks away (%.1f vertical) from the goal at %s",
				horizontal, vertical, bot.blockPosition().toShortString()));
			return;
		}
		done = true;
		result = String.format("{\"arrived\":true,\"pos\":[%.1f,%.1f,%.1f],\"goal\":[%d,%d,%d],\"cell\":[%d,%d,%d],\"ticks\":%d,\"dug\":%d}",
			bot.getX(), bot.getY(), bot.getZ(), goal.getX(), goal.getY(), goal.getZ(),
			floor(bot.getX()), floor(bot.getY()), floor(bot.getZ()), ticks, dug);
		AIBrainMod.LOGGER.info("WalkTask arrived at {} in {} ticks", bot.blockPosition().toShortString(), ticks);
	}

	private void fail(String why) {
		done = true;
		failed = true;
		reason = why + String.format(" [reached %d/%d waypoints, %d ticks without arrival, next waypoint %s, bot at %s]",
			Math.min(index, path.size()), path.size(), refusedSteps, waypoint(index), botPos());
		result = "{\"arrived\":false,\"error\":\"" + reason.replace("\"", "'") + "\",\"cell\":["
			+ floor(lastX) + "," + floor(lastY) + "," + floor(lastZ) + "],\"dug\":" + dug + "}";
		AIBrainMod.LOGGER.warn("WalkTask failed: {}", reason);
	}

	private String waypoint(int at) {
		if (path.isEmpty()) {
			return "none";
		}
		Vec3 p = path.get(Math.min(at, path.size() - 1));
		return String.format("%.1f,%.1f,%.1f", p.x, p.y, p.z);
	}

	private String botPos() {
		return String.format("%.1f,%.1f,%.1f", lastX, lastY, lastZ);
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
