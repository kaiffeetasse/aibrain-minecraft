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
		assertEquals(List.of("direct", "budget_retry", "waypoints", "detour"), Navigator.lastTried());
		assertTrue(millis < 5000, "ladder must stay bounded, took " + millis + " ms");
		assertNotNull(Navigator.lastFailure());
	}
}
