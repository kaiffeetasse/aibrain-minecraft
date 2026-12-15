package gg.kai.aibrain.bot;

import net.minecraft.core.BlockPos;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.phys.Vec3;

import java.util.ArrayList;
import java.util.List;

import gg.kai.aibrain.AIBrainMod;
import gg.kai.aibrain.util.GridAStar;

/**
 * Adapts the loader-independent {@link GridAStar} to a Minecraft level.
 *
 * <p>Movement rules a player would follow: walk on solid ground, step up one
 * block, drop up to three blocks, never walk into lava, fire or cactus, and do
 * not cut diagonal corners through solid blocks.</p>
 *
 * <p>With digging allowed, a same-height axis-aligned neighbour whose feet or
 * head block is solid but breakable is also reachable; that edge costs
 * {@code 1 + sum of break costs}. A dig-up edge climbs one block onto an
 * axis neighbour: it opens the cell above the bot's head, then the target's
 * head and feet cells, and costs {@code 1 + 1.2 + sum of break costs}. With an
 * empty dig list it is a plain step up out of a dug cell, which the walk rule
 * refuses because the static terrain still reads that cell as solid. Digging
 * never happens diagonally or on a drop.</p>
 */
public final class Navigator {
	public static final int MAX_RANGE = 128;
	static final int DEFAULT_NODES = 30000; // 6000 exhausted on 20-block desert walks (2026-12-09)
	/**
	 * Budget for goals up to {@link #SHORT_GOAL} blocks away.
	 *
	 * <p>With digging allowed every cell has up to 26 edges and the frontier
	 * explodes inside a cave, so a five-block move ran out of the default
	 * budget: measured 2026-12-07 08:25:50 {@code no path from 615, 84, 606 to
	 * 620, 84, 606: search budget exhausted after 6000 nodes (5 blocks to the
	 * goal)}. A short goal is cheap to verify, so it gets the larger budget;
	 * long goals keep the small one so a hopeless search still ends quickly.</p>
	 */
	private static final int SHORT_NODES = 60000;
	/** Distance up to which {@link #SHORT_NODES} applies. */
	static final int SHORT_GOAL = 64;
	private static final List<BlockPos> NO_DIG = List.of();

	/**
	 * Ladder stage 1: budget for the retry of the identical goal, so a used-up
	 * search is a reason to look harder, not to give up (BOT-12).
	 */
	static final int RETRY_NODES = 120000;
	/**
	 * Ceiling for all searches of one escalation ladder call.
	 *
	 * <p>Pathfinding runs synchronously on the server tick thread. The ladder
	 * may try up to a dozen plans, so without a ceiling a hopeless goal could
	 * stall the server for seconds. 360 000 nodes is roughly the cost of three
	 * full retry searches and still bounded. Raised from 240 000 on 2026-12-15:
	 * direct (30k) + budget_retry (120k) alone crossed the old walk limit
	 * (240k − 120k reserve), so the waypoints stage — the one that bridges
	 * natural terrain in hops — never ran on long goals (live t264, leg from
	 * 960,90,895 toward 895,69,837 exhausted after 90 000 digout nodes).</p>
	 */
	static final int LADDER_MAX_EXPANDED = 360000;

	/**
	 * Nodes the ladder keeps free for the dig-out stage.
	 *
	 * <p>BOT-12: measured 2026-12-10 17:58 at 568,78,602 — four legs (40
	 * blocks) went fine, then the walk stages alone burnt the whole ladder
	 * budget and the dig-out stage never ran ("search budget exhausted after
	 * 60000 nodes, 12 blocks to the goal"). Reserving a slice means the one
	 * stage that can leave a gully always gets its turn, whatever the walk
	 * stages cost.</p>
	 */
	static final int DIG_RESERVE = RETRY_NODES;
	/** Waypoint spacing tried in ladder stage 2, longest first. */
	private static final int[] HOPS = {48, 24, 12};
	/** Sideways distances tried in ladder stage 3. */
	private static final int[] DETOURS = {12, 24};
	/**
	 * Most blocks the dig-out stage may break on one leg.
	 *
	 * <p>BOT-12: a body in a 2-block gully has no walk edge out — every
	 * neighbour cell at feet level is solid — so stages 1–3 fail and the order
	 * ends BLOCKED 130 blocks from a reachable goal (measured 2026-12-10
	 * 16:50 on t264 at 568,78,602). A player digs a staircase out; that is the
	 * stage this constant bounds. Digging costs {@link NavTerrain#DIG_COST}
	 * per block, so A* only chooses it when no walk route exists at all —
	 * but a hypothetical 28-block tunnel must still be refused.</p>
	 */
	static final int MAX_ESCAPE_DIGS = 12;

	/**
	 * Why the last {@link #plan} call returned null, or "" when it planned.
	 *
	 * <p>Planning runs on the server tick thread, so a single field is enough
	 * and stays readable from the task that just failed. Before this, every
	 * failure read "no path from A to B" — the agent could not tell a wall
	 * from a used-up search budget and retried the same goal. Measured
	 * 2026-12-07 08:13–08:18: 20 such messages in five minutes.</p>
	 */
	private static volatile String lastFailure = "";

	/** Reason the last plan failed; empty when it succeeded. */
	public static String lastFailure() {
		return lastFailure;
	}

	/** Nodes the last {@link #plan} expanded; 0 for the early rejections. */
	private static volatile int lastExpanded;

	/** Nodes the last plan expanded — lets the ladder keep its total bounded. */
	public static int lastExpanded() {
		return lastExpanded;
	}

	/** Strategies of the last escalated route (empty when the last plan was direct). */
	private static volatile List<String> lastTried = List.of();

	/** Ladder stages tried by the last {@link #findPersistentWalkRoute} call. */
	public static List<String> lastTried() {
		return lastTried;
	}

	/**
	 * One leg of an escalated route plus the legs still to go.
	 *
	 * <p>{@code steps} is the planned path for {@code leg}; {@code rest} holds
	 * the following targets in order, the last one always the real goal. The
	 * caller walks {@code steps}, then asks again from where it really stands
	 * (BOT-12: an accepted job ends with OK or BLOCKED, never with "no path").</p>
	 */
	public record Route(List<Step> steps, BlockPos leg, List<BlockPos> rest, List<String> strategies,
		int hops) {
	}

	/** One path node: where the feet go, and which blocks to break first (head, then feet). */
	public record Step(BlockPos feet, List<BlockPos> dig) {
		public Vec3 waypoint() {
			return new Vec3(feet.getX() + 0.5, feet.getY(), feet.getZ() + 0.5);
		}
	}

	private Navigator() {
	}

	/** Walk-only path (never digs); BuildBoxTask and AttackTask rely on that. */
	public static List<Vec3> findPath(ServerLevel level, BlockPos start, BlockPos goal) {
		return findPath(level, start, goal, DEFAULT_NODES);
	}

	public static List<Vec3> findPath(ServerLevel level, BlockPos start, BlockPos goal, int maxNodes) {
		List<Step> steps = plan(NavTerrain.of(level, null), start, goal, maxNodes, false);
		if (steps == null) {
			return null;
		}
		List<Vec3> path = new ArrayList<>(steps.size());
		for (Step step : steps) {
			path.add(step.waypoint());
		}
		return path;
	}

	/** Path that may dig through blocks the bot can break — only for mining a target block. */
	public static List<Step> findRoute(ServerLevel level, AIBrainPlayer bot, BlockPos start, BlockPos goal) {
		return plan(NavTerrain.of(level, bot), start, goal, budgetFor(start, goal), true);
	}

	/**
	 * Walking route that never digs. MoveTo and every "go there" step use this:
	 * 2026-12-09 the user watched the bot mine sand while it was only supposed to
	 * bring wood — the digging came from the path, not from the task.
	 */
	public static List<Step> findWalkRoute(ServerLevel level, AIBrainPlayer bot, BlockPos start, BlockPos goal) {
		return plan(NavTerrain.of(level, bot), start, goal, budgetFor(start, goal), false);
	}

	/** Node budget for this goal: a larger one for short, cave-sized moves. */
	static int budgetFor(BlockPos start, BlockPos goal) {
		return Math.sqrt(start.distSqr(goal)) <= SHORT_GOAL ? SHORT_NODES : DEFAULT_NODES;
	}

	/** Blocks a route would break in total — the bound the dig-out stage watches. */
	public static int digs(List<Step> steps) {
		int count = 0;
		for (Step step : steps) {
			count += step.dig().size();
		}
		return count;
	}

	/**
	 * Walk route to {@code goal} that does not stop at the first failed plan.
	 *
	 * <p>BOT-12: "no path" is a state, not a result. The ladder tries the plain
	 * plan, then the same goal with four times the budget, then the goal split
	 * into waypoints, then a sideways step out of the blocked line. Every call
	 * returns either a walkable leg (with the remaining targets) or null plus
	 * the stages that were tried, so the caller can report BLOCKED with proof
	 * instead of inventing a reason.</p>
	 */
	public static Route findPersistentWalkRoute(ServerLevel level, AIBrainPlayer bot, BlockPos start,
		BlockPos goal) {
		return ladder(NavTerrain.of(level, bot), start, goal, false, budgetFor(start, goal));
	}

	/**
	 * Node budget the walk stages of the ladder may spend: everything but the
	 * escape reserve. When digging is already allowed the caller *is* the
	 * dig-out stage, so it may use the full ladder.
	 */
	static int walkLimit(boolean allowDig) {
		return allowDig ? LADDER_MAX_EXPANDED : LADDER_MAX_EXPANDED - DIG_RESERVE;
	}

	static Route ladder(NavTerrain terrain, BlockPos start, BlockPos goal, boolean allowDig, int baseBudget) {
		List<String> tried = new ArrayList<>(5);
		int spent = 0;
		// The walk stages may not eat the slice the dig-out stage needs: in a
		// gully every walk search fails anyway, and without the reserve the
		// ladder reports BLOCKED with the escape unexplored (BOT-12).
		int walkLimit = walkLimit(allowDig);
		// A body that stands on a partial block (slab, dirt path, snow layer)
		// has its block position inside that block, so the start cell reads as
		// solid and A* expands two nodes and gives up. Measured 2026-12-10
		// 16:37: the bot stood in a gully at 609,98,588 and every further
		// plan said "no legal move reaches it (explored 2 nodes)" — the ladder
		// cannot help while it plans from a cell that is not passable.
		BlockPos from = start;
		if (!terrain.passable(from) && terrain.passable(from.above())) {
			from = from.above();
		}
		start = from;

		List<Step> direct = plan(terrain, start, goal, baseBudget, allowDig);
		spent += lastExpanded;
		if (direct != null) {
			lastTried = List.of("direct");
			return new Route(direct, goal, List.of(), lastTried, 0);
		}
		tried.add("direct");

		if (spent < walkLimit) {
			// Cap the retry so at least one waypoint hop (SHORT_NODES) still
			// fits under the walk limit: an uncapped retry can burn the whole
			// slice on the identical search and starve the hop stage.
			int retryBudget = Math.min(Math.max(baseBudget * 4, RETRY_NODES),
					Math.max(baseBudget, walkLimit - spent - SHORT_NODES));
			List<Step> retry = plan(terrain, start, goal, retryBudget, allowDig);
			spent += lastExpanded;
			tried.add("budget_retry");
			if (retry != null) {
				lastTried = List.copyOf(tried);
				return new Route(retry, goal, List.of(), lastTried, 0);
			}
		}

		if (spent < walkLimit) {
			tried.add("waypoints");
			for (int hop : HOPS) {
				if (spent >= walkLimit) {
					break;
				}
				List<BlockPos> points = waypoints(terrain, start, goal, hop);
				if (points.size() < 2) {
					continue; // goal lies within one hop: that is the direct plan again
				}
				BlockPos first = points.get(0);
				List<Step> steps = plan(terrain, start, first, budgetFor(start, first), allowDig);
				spent += lastExpanded;
				if (steps != null) {
					lastTried = List.copyOf(tried);
					return new Route(steps, first, List.copyOf(points.subList(1, points.size())), lastTried,
						points.size() - 1);
				}
			}
		}

		// Stage 2b — dig out. Walking cannot reach the goal: either every
		// neighbour cell at feet level is solid (a gully two blocks deep,
		// measured 2026-12-10 16:50 at 568,78,602) or the reachable region is
		// a dead end. A player breaks a staircase out of a hole; this is that
		// move, and it runs before the sideways detour, which from inside a
		// hole only repicks cells the planner already rejected.
		//
		// The dig cost (5 per block against 1 per walk step) keeps this from
		// becoming a tunnelling shortcut: A* prefers any walk route, so the
		// stage only breaks blocks where walking is impossible. The cap keeps
		// a single leg honest — a 12-block tunnel is the limit, not a mine.
		if (!allowDig && spent < LADDER_MAX_EXPANDED) {
			tried.add("digout");
			List<BlockPos> aims = new ArrayList<>(2);
			if (Math.sqrt(start.distSqr(goal)) <= MAX_RANGE) {
				aims.add(goal);
			} else {
				List<BlockPos> far = waypoints(terrain, start, goal, HOPS[0]);
				aims.add(far.isEmpty() ? goal : far.get(0));
			}
			for (BlockPos aim : aims) {
				if (spent >= LADDER_MAX_EXPANDED) {
					break;
				}
				int room = Math.min(Math.max(baseBudget, RETRY_NODES), LADDER_MAX_EXPANDED - spent);
				List<Step> steps = plan(terrain, start, aim, room, true);
				spent += lastExpanded;
				if (steps == null || digs(steps) > MAX_ESCAPE_DIGS) {
					continue;
				}
				lastTried = List.copyOf(tried);
				List<BlockPos> rest = aim.equals(goal) ? List.of() : List.of(goal);
				return new Route(steps, aim, rest, lastTried, rest.size());
			}
		}

		if (spent < LADDER_MAX_EXPANDED) {
			tried.add("detour");
			for (int side : new int[] {1, -1}) {
				for (int distance : DETOURS) {
					if (spent >= LADDER_MAX_EXPANDED) {
						break;
					}
					BlockPos aside = sideways(terrain, start, goal, side * distance);
					if (aside == null) {
						continue;
					}
					List<Step> steps = plan(terrain, start, aside, budgetFor(start, aside), allowDig);
					spent += lastExpanded;
					if (steps != null) {
						lastTried = List.copyOf(tried);
						return new Route(steps, aside, List.of(goal), lastTried, 0);
					}
				}
			}
		}

		lastTried = List.copyOf(tried);
		// F-186: a BLOCKED ladder must say which stage died how — "exhausted"
		// (budget) and "no legal move" (terrain) need opposite fixes, and
		// live runs measured both behind the same bare "no path".
		AIBrainMod.LOGGER.warn("Navigator ladder BLOCKED {} -> {} tried={} failure='{}' expanded={}",
				start.toShortString(), goal.toShortString(), tried, lastFailure, lastExpanded);
		return null;
	}

	/**
	 * Targets from {@code start} toward {@code goal} every {@code hop} blocks,
	 * the last one the goal itself. Each middle point is snapped to a spot with
	 * ground under it, because the straight line runs through cliffs and lakes.
	 */
	static List<BlockPos> waypoints(NavTerrain terrain, BlockPos start, BlockPos goal, int hop) {
		double dx = goal.getX() - start.getX();
		double dz = goal.getZ() - start.getZ();
		double distance = Math.sqrt(dx * dx + dz * dz);
		List<BlockPos> points = new ArrayList<>();
		if (distance <= hop) {
			return points; // nothing to split
		}
		int count = (int) Math.ceil(distance / hop);
		for (int i = 1; i <= count; i++) {
			if (i == count) {
				points.add(goal);
				break;
			}
			double f = i * hop / distance;
			BlockPos rough = new BlockPos((int) Math.floor(start.getX() + dx * f), start.getY(),
				(int) Math.floor(start.getZ() + dz * f));
			BlockPos spot = standingSpot(terrain, rough);
			points.add(spot == null ? rough : spot);
		}
		return points;
	}

	/**
	 * A cell near {@code around} with two blocks of room and solid ground below it.
	 *
	 * <p>F-186: the search is a column search, not a window around a guessed
	 * height. The old ±6 scan around the start Y found nothing below a cliff
	 * (arena edge y90 over terrain at y62, measured on t264 2026-12-15), so
	 * waypoints kept the start height, floated in mid-air over the drop and
	 * the hop stage burned its whole budget on the plateau. Scanning the
	 * column from the top returns the highest standable cell, the same rule
	 * {@code GatherWoodTask.legGoal} already uses for its legs.</p>
	 */
	static BlockPos standingSpot(NavTerrain terrain, BlockPos around) {
		for (int dy = 2; dy >= -96; dy--) {
			BlockPos cell = around.offset(0, dy, 0);
			if (terrain.passable(cell) && terrain.passable(cell.above()) && terrain.solid(cell.below())) {
				return cell;
			}
		}
		return null;
	}

	/** The standing cell {@code offset} blocks perpendicular to the start-goal line. */
	static BlockPos sideways(NavTerrain terrain, BlockPos start, BlockPos goal, int offset) {
		double dx = goal.getX() - start.getX();
		double dz = goal.getZ() - start.getZ();
		double length = Math.sqrt(dx * dx + dz * dz);
		if (length < 1.0) {
			return null;
		}
		BlockPos rough = new BlockPos((int) Math.round(start.getX() - dz / length * offset), start.getY(),
			(int) Math.round(start.getZ() + dx / length * offset));
		return standingSpot(terrain, rough);
	}

	/**
	 * Path from {@code start} to {@code goal}, both included, or null.
	 *
	 * <p>{@link GridAStar} only sees edge costs. The dig lists are rebuilt after
	 * the search from each consecutive node pair with the same rules the cost
	 * used, so the returned steps always match the edges A* chose.</p>
	 */
	public static List<Step> plan(NavTerrain terrain, BlockPos start, BlockPos goal, int maxNodes, boolean allowDig) {
		lastExpanded = 0;
		if (start.distSqr(goal) > (long) (MAX_RANGE + 2) * (MAX_RANGE + 2)) {
			lastFailure = String.format("goal is %.0f blocks away, the planner stops at %d",
				Math.sqrt(start.distSqr(goal)), MAX_RANGE);
			return null;
		}
		// Standing on a partial block (dirt path, farmland, soul sand) puts the
		// block position inside that block: plan from the cell above. Only for
		// digging routes, so findPath keeps its exact results.
		if (allowDig && !terrain.passable(start) && terrain.passable(start.above())) {
			start = start.above();
		}
		if (!terrain.passable(goal) && !terrain.passable(goal.above())) {
			lastFailure = "goal " + goal.toShortString() + " is solid, no room for a standing body";
			return null;
		}
		Rules rules = new Rules(terrain, allowDig);
		GridAStar.Outcome outcome = GridAStar.search(
			rules,
			new GridAStar.Node(start.getX(), start.getY(), start.getZ()),
			new GridAStar.Node(goal.getX(), goal.getY(), goal.getZ()),
			maxNodes,
			// Radius 1 treated every cell within a 3x3x3 cube around the goal as
			// reached, so move_to to an adjacent block returned a one-node path
			// and the bot "arrived" without moving. Paths must end on the goal
			// itself; an unreachable goal has to fail loudly instead.
			0
		);
		List<GridAStar.Node> nodes = outcome.path();
		lastExpanded = outcome.expanded();
		if (nodes == null || nodes.isEmpty()) {
			lastFailure = outcome.exhausted()
				? String.format("search budget exhausted after %d nodes (%.0f blocks to the goal)",
					outcome.expanded(), Math.sqrt(start.distSqr(goal)))
				: String.format("no legal move reaches it (explored %d nodes, %.0f blocks to the goal)",
					outcome.expanded(), Math.sqrt(start.distSqr(goal)));
			return null;
		}
		lastFailure = "";
		List<Step> steps = new ArrayList<>(nodes.size());
		BlockPos previous = null;
		for (GridAStar.Node node : nodes) {
			BlockPos feet = new BlockPos(node.x(), node.y(), node.z());
			List<BlockPos> dig = NO_DIG;
			if (previous != null && rules.walkCost(previous, feet) < 0.0) {
				// Same order as enterCost: walk, dig through, dig up.
				dig = rules.digThrough(previous, feet);
				if (dig == null) {
					dig = rules.digUp(previous, feet);
				}
				if (dig == null) {
					// Cannot happen: A* only follows edges with a legal cost.
					throw new IllegalStateException("edge " + previous + " -> " + feet + " has no legal move");
				}
			}
			steps.add(new Step(feet, dig));
			previous = feet;
		}
		return steps;
	}

	private static final class Rules implements GridAStar.World {
		private final NavTerrain t;
		private final boolean allowDig;
		/** F-186: A* asks for the same fall cell from up to 26 neighbours. */
		private final java.util.HashMap<BlockPos, Double> fallCache = new java.util.HashMap<>();
		/** F-186: water depth below the surface, cached per cell like fallCost. */
		private final java.util.HashMap<BlockPos, Integer> waterDepthCache = new java.util.HashMap<>();

		Rules(NavTerrain terrain, boolean allowDig) {
			this.t = terrain;
			this.allowDig = allowDig;
		}
		@Override
		public boolean inBounds(int x, int y, int z) {
			return t.inBounds(new BlockPos(x, y, z));
		}

		@Override
		public double enterCost(int fromX, int fromY, int fromZ, int x, int y, int z) {
			BlockPos from = new BlockPos(fromX, fromY, fromZ);
			BlockPos to = new BlockPos(x, y, z);
			double walk = walkCost(from, to);
			if (walk >= 0.0 || !allowDig) {
				return walk;
			}
			List<BlockPos> dig = digThrough(from, to);
			if (dig != null) {
				return 1.0 + breakCost(dig);
			}
			dig = digUp(from, to);
			if (dig != null) {
				return 1.0 + 1.2 + breakCost(dig);
			}
			return -1;
		}

		private double breakCost(List<BlockPos> dig) {
			double cost = 0.0;
			for (BlockPos block : dig) {
				cost += t.breakCost(block);
			}
			return cost;
		}

		/** The walk-only edge cost, unchanged from before digging existed. */
		double walkCost(BlockPos from, BlockPos to) {
			int x = to.getX();
			int y = to.getY();
			int z = to.getZ();
			int fromX = from.getX();
			int fromY = from.getY();
			int fromZ = from.getZ();
			int dy = y - fromY;

			if (isDangerous(to) || isDangerous(to.above())) {
				return -1;
			}
			if (dy < -1) {
				return -1;
			}

			boolean standable = isStandable(to);
			double extra = 0.0;
			// Water is crossable but expensive: 2026-12-09 the bot walked a river
			// and drowned after 15 s. Dry detours win now, wide water still counts.
			// F-186: deep cells cost more than surface cells — without a depth
			// term A* dives diagonally through a lake (euclid-shortcut through
			// the water body) and the executor cannot hold the diagonal swim
			// (measured live t264: paths sinking to y42 in a lake whose
			// surface route at y62 was open the whole time).
			if (isWater(to)) {
				extra += 6.0 + 0.75 * waterDepth(to);
			}
			if (!standable) {
				double fall = fallCost(to);
				if (fall < 0.0) {
					return -1;
				}
				// F-186: charge the fall once, at the edge. Every shaft cell
				// below repeats the same column scan result; pricing each of
				// them at full depth made the shaft cost ~150 on top of the
				// walk, so A* expanded the whole plateau (f < optimal)
				// before committing to the edge and exhausted the budget —
				// measured live on t264 2026-12-15, all legs BLOCKED with
				// "exhausted" despite the legal water landing.
				extra += isStandable(from) ? fall : 0.25;
			}
			// Stepping up requires solid footing on the source block.
			if (dy > 0 && !isStandable(from)) {
				return -1;
			}
			// A step up happens inside the source column: the body rises there to
			// the target's feet level, so that cell and the head cell above it must
			// be free. Without this check A* routed through a one-block step under
			// a solid ceiling — measured 2026-12-07 18:23: the body stood at
			// 576.6,100.0,605.5, the waypoint at 576.5,101.0,604.5, the source
			// column's cell (576,102,605) was stone. The body could neither rise
			// (head blocked) nor step across (the step block at feet level), and
			// WalkTask retried the same impossible waypoint for 57 s twice.
			if (dy > 0) {
				if (!isPassable(new BlockPos(fromX, y, fromZ))
					|| !isPassable(new BlockPos(fromX, y + 1, fromZ))) {
					return -1;
				}
			}
			if (x != fromX && z != fromZ) {
				// Jumping diagonally onto a block corner does not work for the
				// body: the side cells are air, but the 0.6-wide box scrapes the
				// corner and stepToward never gets up. Measured 2026-12-10
				// 17:41 at 559,70,597: waypoint 560.5,71.0,598.5, 81 ticks
				// without a single block of movement, 8 identical re-plans.
				// A staircase (one axis at a time) is what a player walks.
				if (dy > 0) {
					return -1;
				}
				if (!isPassable(new BlockPos(x, y, fromZ)) || !isPassable(new BlockPos(fromX, y, z))) {
					return -1;
				}
				extra += 0.41421356;
			}
			if (dy > 0) {
				extra += 1.2;
			}
			if (isWater(to)) {
				extra += 1.0;
			}
			return 1.0 + extra;
		}

		/**
		 * Blocks to break so the bot can step from {@code from} to {@code to}
		 * (head first, then feet), or null when that is not a legal dig edge:
		 * not a same-height axis neighbour, no floor under either cell, a
		 * dangerous cell, a falling block that would drop into the opened head
		 * cell, or a block that must not be broken.
		 */
		List<BlockPos> digThrough(BlockPos from, BlockPos to) {
			if (to.getY() != from.getY() || from.distManhattan(to) != 1) {
				return null;
			}
			// The source must have a floor: never dig from a mid-air (falling) node.
			if (!t.solid(from.below()) || !t.solid(to.below())) {
				return null;
			}
			if (isDangerous(to) || isDangerous(to.above()) || t.falls(to.above(2))) {
				return null;
			}
			List<BlockPos> dig = digList(List.of(to.above(), to));
			return dig == null || dig.isEmpty() ? null : dig;
		}

		/**
		 * Blocks to break so the bot can climb from {@code from} onto the axis
		 * neighbour one block up ({@code to}): the cell above its own head, then
		 * the target's head and feet cells. Empty when all three are open (a step
		 * up out of a dug cell); null when the move is not a legal dig-up edge.
		 */
		List<BlockPos> digUp(BlockPos from, BlockPos to) {
			if (to.getY() != from.getY() + 1 || from.distManhattan(to) != 2
				|| (to.getX() != from.getX() && to.getZ() != from.getZ())) {
				return null;
			}
			if (!t.solid(from.below()) || !t.solid(to.below())) {
				return null;
			}
			if (isDangerous(to) || isDangerous(to.above())) {
				return null;
			}
			// Gravel above the opened cells would drop onto the bot or into the step.
			if (t.falls(from.above(3)) || t.falls(to.above(2))) {
				return null;
			}
			return digList(List.of(from.above(2), to.above(), to));
		}

		/** The non-passable cells among {@code cells}, or null if one of them must not be broken. */
		private List<BlockPos> digList(List<BlockPos> cells) {
			List<BlockPos> dig = new ArrayList<>(cells.size());
			for (BlockPos block : cells) {
				if (t.passable(block)) {
					continue;
				}
				// lavaBeside is also part of the level's breakCost; checking it here
				// keeps the rule for every terrain.
				if (t.breakCost(block) < 0 || t.lavaBeside(block)) {
					return null;
				}
				dig.add(block);
			}
			return List.copyOf(dig);
		}

		private boolean isPassable(BlockPos pos) {
			return t.passable(pos);
		}

		/** Two blocks of clearance and solid ground (or water) underneath. */
		private boolean isStandable(BlockPos pos) {
			if (!isPassable(pos) || !isPassable(pos.above())) {
				return false;
			}
			return t.solid(pos.below()) || isWater(pos);
		}

		/** Deepest fall into water the planner will step into. */
		static final int MAX_WATER_FALL_SCAN = 96;

		/**
		 * Cost of dropping down to a landing spot, or -1.
		 *
		 * <p>Hard landing: solid ground within three blocks, the vanilla
		 * no-damage range. Water landing (F-186): water negates fall damage at
		 * any depth, so a drop into water stays legal deeper than that — the
		 * arena on t264 is a bedrock platform whose west edge falls 27 blocks
		 * into water (RCON probe 2026-12-15: bedrock y89 at x940, air at x939,
		 * water y61), and without this edge every walk stage expanded the whole
		 * plateau and reported BLOCKED. The scan stops at the first solid or
		 * dangerous cell: a deep hard landing or anything dangerous underneath
		 * the fall shaft stays illegal, exactly as before.</p>
		 */
		private double fallCost(BlockPos pos) {
		return fallCache.computeIfAbsent(pos, this::fallCostScan);
	}

	private double fallCostScan(BlockPos pos) {
			if (!isPassable(pos) || !isPassable(pos.above())) {
				return -1.0;
			}
			for (int depth = 1; depth <= MAX_WATER_FALL_SCAN; depth++) {
				BlockPos below = pos.below(depth);
				if (t.solid(below)) {
					return isDangerous(below) || depth > 3 ? -1.0 : 0.5 * depth;
				}
				if (isWater(below)) {
					// Entry price only (see walkCost): deep enough to prefer any
					// walk detour, cheap enough that a 27-block shaft does not
					// price the whole plateau as "cheaper than the fall".
					return 1.0 + 0.1 * depth;
				}
				if (isDangerous(below) || !isPassable(below)) {
					return -1.0;
				}
			}
			return -1.0;
		}

		private boolean isWater(BlockPos pos) {
			return t.water(pos);
		}

		/** Water cells above {@code pos} up to the surface (0 at the top cell), capped. */
		private int waterDepth(BlockPos pos) {
			return waterDepthCache.computeIfAbsent(pos, p -> {
				int depth = 0;
				BlockPos above = p;
				while (depth < 24 && isWater(above.above())) {
					above = above.above();
					depth++;
				}
				return depth;
			});
		}

		private boolean isDangerous(BlockPos pos) {
			return t.dangerous(pos);
		}
	}
}
