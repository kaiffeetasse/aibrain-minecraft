package gg.kai.aibrain.bot;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

import net.minecraft.core.BlockPos;
import org.junit.jupiter.api.Test;

/**
 * BOT-12: a goal that the first plan cannot reach must still be reached —
 * over a bigger budget, over waypoints, or over a sideways step — and a goal
 * that is genuinely unreachable must end with the list of strategies, not a
 * bare "no path".
 */
class RouteLadderTest {
	private static final BlockPos START = new BlockPos(0, 1, 0);

	/** Flat corridor: unbreakable ground at y=0, air above, walls as given. */
	private static final class Flat implements NavTerrain {
		private final int maxX;
		private final int halfZ;
		private final Map<BlockPos, Double> walls = new HashMap<>();
		private final Set<BlockPos> holes = new HashSet<>();

		Flat(int maxX, int halfZ) {
			this.maxX = maxX;
			this.halfZ = halfZ;
		}

		Flat wall(int x, int height) {
			for (int z = -halfZ; z <= halfZ; z++) {
				for (int y = 1; y <= height; y++) {
					walls.put(new BlockPos(x, y, z), -1.0);
				}
			}
			return this;
		}

		private boolean ground(BlockPos p) {
			return p.getY() == 0 && p.getX() >= -2 && p.getX() <= maxX && Math.abs(p.getZ()) <= halfZ
				&& !holes.contains(p);
		}

		@Override
		public boolean passable(BlockPos p) {
			return !ground(p) && !walls.containsKey(p);
		}

		@Override
		public boolean solid(BlockPos p) {
			return !passable(p);
		}

		@Override
		public boolean water(BlockPos p) {
			return false;
		}

		@Override
		public boolean dangerous(BlockPos p) {
			return false;
		}

		@Override
		public boolean falls(BlockPos p) {
			return false;
		}

		@Override
		public boolean lava(BlockPos p) {
			return false;
		}

		@Override
		public double breakCost(BlockPos p) {
			return ground(p) ? -1.0 : walls.getOrDefault(p, 0.0);
		}
	}

	@Test
	void budgetRetryReachesTheSameGoal() {
		// 30 blocks of straight corridor with a budget that cannot cover them
		// (30 nodes are expanded in the first few rings, the goal is 30 away).
		Flat terrain = new Flat(40, 4);
		BlockPos goal = new BlockPos(30, 1, 0);

		Navigator.Route route = Navigator.ladder(terrain, START, goal, false, 5);

		assertNotNull(route, "stage 1 must retry instead of giving up");
		assertEquals(goal, route.leg());
		assertTrue(route.strategies().contains("budget_retry"), route.strategies().toString());
		assertTrue(route.rest().isEmpty());
		assertEquals(goal, route.steps().get(route.steps().size() - 1).feet());
	}

	@Test
	void waypointsSplitAGoalBeyondThePlannerRange() {
		// 200 blocks away: the planner stops at 128 by rule, so only waypoints
		// of at most 64 blocks can bring the body there (BOT-12 stage 2).
		Flat terrain = new Flat(210, 4);
		BlockPos goal = new BlockPos(200, 1, 0);

		Navigator.Route route = Navigator.ladder(terrain, START, goal, false, Navigator.DEFAULT_NODES);

		assertNotNull(route, "waypoints must bridge a goal beyond MAX_RANGE");
		assertTrue(route.strategies().contains("waypoints"), route.strategies().toString());
		assertTrue(route.hops() >= 2, "expected at least two legs, got " + route.hops());
		assertEquals(goal, route.rest().get(route.rest().size() - 1), "last leg must be the real goal");
		for (BlockPos point : route.rest()) {
			assertTrue(Math.sqrt(START.distSqr(point)) <= 4 * Navigator.SHORT_GOAL);
		}
	}

	@Test
	void unreachableGoalEndsWithEveryStrategyTried() {
		// Wall across the whole corridor, unbreakable: no plan can ever exist.
		Flat terrain = new Flat(60, 4).wall(10, 4);
		BlockPos goal = new BlockPos(30, 1, 0);

		long started = System.nanoTime();
		Navigator.Route route = Navigator.ladder(terrain, START, goal, false, Navigator.DEFAULT_NODES);
		long millis = (System.nanoTime() - started) / 1_000_000;

		assertNull(route, "a blocked line must not invent a route");
		assertEquals(List.of("direct", "budget_retry", "waypoints", "digout", "detour"), Navigator.lastTried());
		assertTrue(millis < 5000, "ladder must stay bounded, took " + millis + " ms");
		assertNotNull(Navigator.lastFailure());
	}

	@Test
	void detourStepsAsideWhenAWallSealsEveryOtherStage() {
		// BOT-12 AC3 (unit proof, 2026-12-15): a 1-block-thick unbreakable
		// wall at x=10 seals the whole corridor (|z| <= 400), and the goal
		// 200 blocks east is beyond MAX_RANGE, so direct and budget_retry
		// are rejected on range alone, every waypoint first point lies east
		// of the wall and is unreachable, and digout cannot break the wall.
		// Only the sideways detour can still return a walkable leg: 12
		// blocks perpendicular to the start-goal line, on the near side.
		// A finite wall would NOT prove this stage — A* simply walks
		// around its end and reports "direct".
		Flat terrain = new Flat(210, 400).wall(10, 4);
		BlockPos goal = new BlockPos(200, 1, 0);

		Navigator.Route route = Navigator.ladder(terrain, START, goal, false, Navigator.DEFAULT_NODES);

		assertNotNull(route, "the detour stage must return a leg instead of giving up");
		assertTrue(route.strategies().contains("detour"), route.strategies().toString());
		assertTrue(route.strategies().contains("direct"), route.strategies().toString());
		assertEquals(new BlockPos(0, 1, 12), route.leg(),
			"first detour tries +12 perpendicular (side +1, DETOURS[0])");
		assertEquals(List.of(goal), route.rest(), "the real goal stays queued after the aside leg");
		assertEquals(0, Navigator.digs(route.steps()), "the aside leg must not dig through the wall");
		assertEquals(route.leg(), route.steps().get(route.steps().size() - 1).feet());
	}

	/**
	 * Ground everywhere at y=0 plus a wall ring around the start cell: the body
	 * stands in a hole two blocks deep, so no plain step leaves it.
	 */
	private static final class Pit implements NavTerrain {
		/** Thickness of the ring: 1 is a one-block rim, 14 a massif. */
		private final int thickness;

		Pit(int thickness) {
			this.thickness = thickness;
		}

		private boolean ring(BlockPos p) {
			int distance = Math.max(Math.abs(p.getX()), Math.abs(p.getZ()));
			return distance >= 1 && distance <= thickness && p.getY() >= 1 && p.getY() <= 2;
		}

		@Override
		public boolean solid(BlockPos p) {
			return p.getY() <= 0 || ring(p);
		}

		@Override
		public boolean passable(BlockPos p) {
			return !solid(p);
		}

		@Override
		public boolean water(BlockPos p) {
			return false;
		}

		@Override
		public boolean dangerous(BlockPos p) {
			return false;
		}

		@Override
		public boolean falls(BlockPos p) {
			return false;
		}

		@Override
		public boolean lava(BlockPos p) {
			return false;
		}

		@Override
		public double breakCost(BlockPos p) {
			return p.getY() <= 0 ? -1.0 : NavTerrain.DIG_COST;
		}
	}

	@Test
	void aBodyInAHoleDigsItselfOut() {
		// BOT-12, measured 2026-12-10 16:50 on t264: the body stood in a
		// two-block gully at 568,78,602 and every walk strategy failed. A
		// player breaks the wall; the ladder must do the same, bounded.
		Pit hole = new Pit(1);
		BlockPos goal = new BlockPos(6, 1, 0);

		Navigator.Route route = Navigator.ladder(hole, START, goal, false, Navigator.DEFAULT_NODES);

		assertNotNull(route, "a hole two blocks deep must not end the order");
		assertTrue(route.strategies().contains("digout"), route.strategies().toString());
		assertEquals(goal, route.leg());
		assertTrue(Navigator.digs(route.steps()) > 0, "the escape has to break the wall");
		assertTrue(Navigator.digs(route.steps()) <= 2, "one rim block is enough: "
			+ Navigator.digs(route.steps()));
		// First move is a step up onto the broken rim, not a tunnel.
		assertTrue(route.steps().get(1).feet().getY() > START.getY(),
			"expected a step up out of the hole, got " + route.steps().get(1));
	}

	@Test
	void digOutIsRefusedWhenTheTunnelWouldBeTooLong() {
		// Rock with two air pockets: the body's cell and the goal 20 blocks
		// east. Walking is impossible, the only route is a 40-block tunnel, so
		// the cap has to refuse it — and the ladder must say the stage ran.
		Rock rock = new Rock(new BlockPos(0, 1, 0), new BlockPos(0, 2, 0),
			new BlockPos(20, 1, 0), new BlockPos(20, 2, 0));
		BlockPos goal = new BlockPos(20, 1, 0);

		// Proof that the refusal is the cap, not a missing route: the very
		// same search with digging allowed finds a 40-block tunnel.
		List<Navigator.Step> tunnel = Navigator.plan(rock, START, goal, Navigator.RETRY_NODES, true);
		assertNotNull(tunnel, "the tunnel must exist, otherwise this test proves nothing");
		assertTrue(Navigator.digs(tunnel) > Navigator.MAX_ESCAPE_DIGS,
			"expected more than " + Navigator.MAX_ESCAPE_DIGS + " digs, got " + Navigator.digs(tunnel));

		Navigator.Route route = Navigator.ladder(rock, START, goal, false, Navigator.DEFAULT_NODES);

		assertNull(route, "a 40-block tunnel must not be walked");
		assertTrue(Navigator.lastTried().contains("digout"), Navigator.lastTried().toString());
	}

	/**
	 * A wide, open basin two blocks deep with a one-block rim: walking out is
	 * impossible, but the walk stages still have a large open floor to search,
	 * so they genuinely burn nodes instead of failing after two expansions.
	 */
	private static final class Basin implements NavTerrain {
		private final int radius;

		Basin(int radius) {
			this.radius = radius;
		}

		private boolean rim(BlockPos p) {
			int distance = Math.max(Math.abs(p.getX()), Math.abs(p.getZ()));
			return distance == radius && p.getY() >= 1 && p.getY() <= 2;
		}

		@Override
		public boolean solid(BlockPos p) {
			return p.getY() <= 0 || rim(p) || Math.abs(p.getY()) > 2;
		}

		@Override
		public boolean passable(BlockPos p) {
			return !solid(p);
		}

		@Override
		public boolean water(BlockPos p) {
			return false;
		}

		@Override
		public boolean dangerous(BlockPos p) {
			return false;
		}

		@Override
		public boolean falls(BlockPos p) {
			return false;
		}

		@Override
		public boolean lava(BlockPos p) {
			return false;
		}

		@Override
		public double breakCost(BlockPos p) {
			return p.getY() <= 0 ? -1.0 : NavTerrain.DIG_COST;
		}
	}

	@Test
	void aWideBasinCannotEatTheEscapeBudget() {
		// BOT-12, measured 2026-12-10 17:58 on t264: the walk stages burnt the
		// whole ladder budget on a gully so the dig-out stage never ran. Here
		// the basin floor is large enough that the walk searches really expand
		// nodes (two full-region searches exceed the walk limit), the goal lies
		// beyond the rim and every waypoint sits outside it: only the reserved
		// dig-out slice can still leave.
		Basin basin = new Basin(100);
		BlockPos insideRim = new BlockPos(99, 1, 0);
		BlockPos goal = new BlockPos(150, 1, 0);

		assertTrue(Navigator.walkLimit(false) < Navigator.LADDER_MAX_EXPANDED,
			"the walk stages must stop short of the ladder budget");
		assertTrue(Navigator.LADDER_MAX_EXPANDED - Navigator.walkLimit(false) >= Navigator.RETRY_NODES,
			"the escape needs at least one full retry-search worth of nodes");

		Navigator.Route route = Navigator.ladder(basin, insideRim, goal, false, 60000);

		assertNotNull(route, "the reserve must keep the escape reachable");
		assertTrue(route.strategies().contains("digout"), route.strategies().toString());
		assertTrue(Navigator.digs(route.steps()) > 0 && Navigator.digs(route.steps()) <= 2,
			"two rim blocks are the whole escape, got " + Navigator.digs(route.steps()));
	}

	/**
	 * A plateau at y&lt;=0 ending at x=5; below the edge is open air down to a
	 * lower floor at y&lt;=-32, optionally with three cells of water on it
	 * (F-186, measured on t264: arena bedrock y89, edge x940, water y61).
	 */
	private static final class Cliff implements NavTerrain {
		private final boolean waterFloor;

		Cliff(boolean waterFloor) {
			this.waterFloor = waterFloor;
		}

		private boolean plateau(BlockPos p) {
			return p.getX() >= -10 && p.getX() <= 5 && Math.abs(p.getZ()) <= 8 && p.getY() <= 0;
		}

		private boolean lowerGround(BlockPos p) {
			return p.getX() >= 6 && p.getX() <= 60 && Math.abs(p.getZ()) <= 8 && p.getY() <= -32;
		}

		@Override
		public boolean passable(BlockPos p) {
			return !solid(p);
		}

		@Override
		public boolean solid(BlockPos p) {
			return plateau(p) || lowerGround(p);
		}

		@Override
		public boolean water(BlockPos p) {
			return waterFloor && p.getX() >= 6 && p.getX() <= 60 && Math.abs(p.getZ()) <= 8
					&& p.getY() >= -31 && p.getY() <= -29;
		}

		@Override
		public boolean dangerous(BlockPos p) {
			return false;
		}

		@Override
		public boolean falls(BlockPos p) {
			return false;
		}

		@Override
		public boolean lava(BlockPos p) {
			return false;
		}

		@Override
		public double breakCost(BlockPos p) {
			return -1.0;
		}
	}

	@Test
	void aFallIntoWaterDescendsACliff() {
		// F-186: the arena plateau ends at a 32-block drop into water. A
		// player steps off and lands in the water without damage (vanilla
		// fall-damage rule), so the walk plan must contain the fall shaft —
		// not burn its whole budget expanding the plateau like the old
		// three-block fall rule did. Nothing may be dug: the edge is a fall.
		Cliff cliff = new Cliff(true);
		BlockPos goal = new BlockPos(20, -31, 0);

		Navigator.Route route = Navigator.ladder(cliff, START, goal, false, Navigator.DEFAULT_NODES);

		assertNotNull(route, "stepping off into water must reach the lower floor");
		assertEquals(goal, route.steps().get(route.steps().size() - 1).feet());
		assertEquals(0, Navigator.digs(route.steps()), "the descent is a fall, not a dig");
		assertTrue(route.steps().stream().anyMatch(s -> s.feet().getY() < -25),
				"the path must contain the fall shaft below the plateau");
	}

	@Test
	void aDeepHardLandingStaysBlocked() {
		// Negative control for the same cliff without water: a 32-block fall
		// onto rock deals lethal damage, so no walk edge may claim it. The
		// ladder must try every stage (including detour spots outside the
		// plateau band) and end BLOCKED instead of inventing the drop.
		Cliff cliff = new Cliff(false);
		BlockPos goal = new BlockPos(20, -31, 0);

		Navigator.Route route = Navigator.ladder(cliff, START, goal, false, 2000);

		assertNull(route, "a deep fall onto rock must not be walked");
		assertEquals(List.of("direct", "budget_retry", "waypoints", "digout", "detour"),
				Navigator.lastTried());
	}

	@Test
	void waypointsSnapToTheColumnBelowACliff() {
		// F-186 second half: a waypoint 48 blocks past the edge must sit on
		// the lower floor (y=-31), not float at the start height (y=1) the
		// old ±6 standingSpot window returned.
		Cliff cliff = new Cliff(true);

		List<BlockPos> points = Navigator.waypoints(cliff, START, new BlockPos(200, -31, 0), 48);

		assertTrue(points.size() >= 2);
		assertEquals(-31, points.get(0).getY(),
				"first waypoint must be the standable cell of its column, got " + points.get(0));
	}

	/** Solid everywhere except the given air cells; stone is breakable, the floor is not. */
	private static final class Rock implements NavTerrain {
		private final Set<BlockPos> air;

		Rock(BlockPos... open) {
			this.air = Set.of(open);
		}

		@Override
		public boolean passable(BlockPos p) {
			return air.contains(p);
		}

		@Override
		public boolean solid(BlockPos p) {
			return !passable(p);
		}

		@Override
		public boolean water(BlockPos p) {
			return false;
		}

		@Override
		public boolean dangerous(BlockPos p) {
			return false;
		}

		@Override
		public boolean falls(BlockPos p) {
			return false;
		}

		@Override
		public boolean lava(BlockPos p) {
			return false;
		}

		@Override
		public double breakCost(BlockPos p) {
			return p.getY() <= 0 ? -1.0 : NavTerrain.DIG_COST;
		}
	}
}
