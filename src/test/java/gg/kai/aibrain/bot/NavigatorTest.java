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

class NavigatorTest {
	private static final BlockPos START = new BlockPos(0, 1, 0);
	private static final int NODES = 6000;

	/**
	 * Corridor world: unbreakable ground at y=0 for x in [-2, 20] and |z| <= halfWidth,
	 * nothing outside it (so there is no detour around the corridor), plus extra solid
	 * blocks with their break cost.
	 */
	private static final class FakeTerrain implements NavTerrain {
		private final int halfWidth;
		private final Map<BlockPos, Double> blocks = new HashMap<>();
		private final Set<BlockPos> holes = new HashSet<>();
		private final Set<BlockPos> falling = new HashSet<>();
		private final Set<BlockPos> lavaCells = new HashSet<>();
		private double groundCost = -1.0;

		FakeTerrain(int halfWidth) {
			this.halfWidth = halfWidth;
		}

		FakeTerrain block(int x, int y, int z, double cost) {
			blocks.put(new BlockPos(x, y, z), cost);
			return this;
		}

		/** A wall across the whole corridor at {@code x}, {@code height} blocks tall. */
		FakeTerrain wall(int x, int height, double cost) {
			for (int z = -halfWidth; z <= halfWidth; z++) {
				for (int y = 1; y <= height; y++) {
					block(x, y, z, cost);
				}
			}
			return this;
		}

		/** Removes one ground block, e.g. to dig a pit into the floor. */
		FakeTerrain hole(int x, int y, int z) {
			holes.add(new BlockPos(x, y, z));
			return this;
		}

		/**
		 * A 1x1 pit at the origin, {@code depth} blocks deep: breakable ground at y=0,
		 * filled layers from y=-depth to y=-1 with {@code layerCost}, and the pit
		 * column cleared down to the floor block at y=-depth.
		 */
		FakeTerrain pit(int depth, double layerCost) {
			groundCost = 5.0;
			for (int x = -2; x <= 20; x++) {
				for (int z = -halfWidth; z <= halfWidth; z++) {
					for (int y = -depth; y <= -1; y++) {
						block(x, y, z, layerCost);
					}
				}
			}
			hole(0, 0, 0);
			for (int y = -depth + 1; y <= -1; y++) {
				blocks.remove(new BlockPos(0, y, 0));
			}
			return this;
		}

		FakeTerrain falls(int x, int y, int z) {
			falling.add(new BlockPos(x, y, z));
			return this;
		}

		FakeTerrain lava(int x, int y, int z) {
			lavaCells.add(new BlockPos(x, y, z));
			return this;
		}

		private boolean ground(BlockPos p) {
			return p.getY() == 0 && p.getX() >= -2 && p.getX() <= 20 && Math.abs(p.getZ()) <= halfWidth
				&& !holes.contains(p);
		}

		@Override
		public boolean passable(BlockPos p) {
			return !ground(p) && !blocks.containsKey(p);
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
			return lavaCells.contains(p);
		}

		@Override
		public boolean falls(BlockPos p) {
			return falling.contains(p);
		}

		@Override
		public boolean lava(BlockPos p) {
			return lavaCells.contains(p);
		}

		@Override
		public double breakCost(BlockPos p) {
			if (ground(p)) {
				return groundCost;
			}
			return blocks.getOrDefault(p, 0.0);
		}
	}

	private static long digSteps(List<Navigator.Step> path) {
		return path.stream().filter(step -> !step.dig().isEmpty()).count();
	}

	@Test
	void straightLineNoDig() {
		BlockPos goal = new BlockPos(10, 1, 0);
		List<Navigator.Step> path = Navigator.plan(new FakeTerrain(2), START, goal, NODES, true);

		assertNotNull(path);
		assertEquals(11, path.size());
		assertEquals(START, path.get(0).feet());
		assertEquals(goal, path.get(path.size() - 1).feet());
		assertEquals(0, digSteps(path));
	}

	@Test
	void wallForcesDig() {
		FakeTerrain terrain = new FakeTerrain(2).wall(5, 3, 5.0);
		List<Navigator.Step> path = Navigator.plan(terrain, START, new BlockPos(10, 1, 0), NODES, true);

		assertNotNull(path);
		assertEquals(1, digSteps(path));
		Navigator.Step dig = path.stream().filter(step -> !step.dig().isEmpty()).findFirst().orElseThrow();
		BlockPos feet = dig.feet();
		assertEquals(5, feet.getX());
		assertEquals(1, feet.getY());
		assertEquals(List.of(feet.above(), feet), dig.dig(), "head block first, then feet block");
	}

	@Test
	void prefersDetourWhenCheap() {
		// Wall across the corridor with a gap two blocks to the side of the straight line.
		FakeTerrain terrain = new FakeTerrain(3).wall(5, 3, 5.0);
		terrain.blocks.remove(new BlockPos(5, 1, 2));
		terrain.blocks.remove(new BlockPos(5, 2, 2));
		List<Navigator.Step> path = Navigator.plan(terrain, START, new BlockPos(10, 1, 0), NODES, true);

		assertNotNull(path);
		assertEquals(0, digSteps(path));
		assertTrue(path.stream().anyMatch(step -> step.feet().equals(new BlockPos(5, 1, 2))));
	}

	@Test
	void unbreakableBlocks() {
		FakeTerrain terrain = new FakeTerrain(2).wall(5, 3, -1.0);
		assertNull(Navigator.plan(terrain, START, new BlockPos(10, 1, 0), NODES, true));
	}

	@Test
	void digDisabledFindsNoPath() {
		FakeTerrain terrain = new FakeTerrain(2).wall(5, 3, 5.0);
		assertNull(Navigator.plan(terrain, START, new BlockPos(10, 1, 0), NODES, false));
	}

	@Test
	void pitEscape() {
		// 1x1 pit of depth 1 at the origin: the ground block is missing, the bot
		// stands on the block below it, surrounded by ground blocks at head-minus-one.
		FakeTerrain terrain = new FakeTerrain(2).hole(0, 0, 0).block(0, -1, 0, -1.0);
		BlockPos start = new BlockPos(0, 0, 0);
		BlockPos goal = new BlockPos(3, 1, 0);
		List<Navigator.Step> path = Navigator.plan(terrain, start, goal, NODES, true);

		assertNotNull(path);
		assertEquals(start, path.get(0).feet());
		assertEquals(goal, path.get(path.size() - 1).feet());
	}

	/** Asserts a path from {@code start} up to the surface goal that climbs one block at a time. */
	private static void assertStaircase(List<Navigator.Step> path, BlockPos start, BlockPos goal) {
		assertNotNull(path, "no way out of the pit");
		assertEquals(start, path.get(0).feet());
		assertEquals(goal, path.get(path.size() - 1).feet());
		for (int i = 1; i < path.size(); i++) {
			int rise = path.get(i).feet().getY() - path.get(i - 1).feet().getY();
			assertTrue(rise == 0 || rise == 1, "step " + i + " rises " + rise + " in " + path);
		}
		assertTrue(digSteps(path) > 0, "a pit with no free step up needs digging");
	}

	@Test
	void pitDepth2Escape() {
		FakeTerrain terrain = new FakeTerrain(2).pit(2, 5.0);
		BlockPos start = new BlockPos(0, -1, 0);
		BlockPos goal = new BlockPos(3, 1, 0);
		assertStaircase(Navigator.plan(terrain, start, goal, NODES, true), start, goal);
	}

	@Test
	void neverStepsDiagonallyUp() {
		// A diagonal step up is a jump into a block corner: the side cells are
		// air, the 0.6-wide body still scrapes it. Measured 2026-12-10 17:41
		// at 559,70,597 — waypoint 560.5,71.0,598.5, 81 ticks without a single
		// block of movement, eight identical re-plans, then BLOCKED 125 blocks
		// from a walkable goal. Stairs climb one axis at a time.
		List<List<Navigator.Step>> paths = List.of(
			Navigator.plan(new FakeTerrain(2).pit(2, 5.0), new BlockPos(0, -1, 0), new BlockPos(3, 1, 0), NODES, true),
			Navigator.plan(new FakeTerrain(2).wall(5, 3, 5.0), START, new BlockPos(10, 1, 0), NODES, true));
		for (List<Navigator.Step> path : paths) {
			assertNotNull(path);
			for (int i = 1; i < path.size(); i++) {
				BlockPos before = path.get(i - 1).feet();
				BlockPos after = path.get(i).feet();
				if (after.getY() > before.getY()) {
					assertTrue(before.getX() == after.getX() || before.getZ() == after.getZ(),
						"diagonal step up " + before.toShortString() + " -> " + after.toShortString());
				}
			}
		}
	}

	@Test
	void pitDepth3Escape() {
		FakeTerrain terrain = new FakeTerrain(2).pit(3, 5.0);
		BlockPos start = new BlockPos(0, -2, 0);
		BlockPos goal = new BlockPos(3, 1, 0);
		assertStaircase(Navigator.plan(terrain, start, goal, NODES, true), start, goal);
	}

	@Test
	void fallingBlockAboveBlocksDigUp() {
		// Unbreakable layer: the only way out is a dig-up step from the pit floor,
		// which opens the cell two above the bot's feet.
		BlockPos start = new BlockPos(0, -1, 0);
		BlockPos goal = new BlockPos(3, 1, 0);
		assertNotNull(Navigator.plan(new FakeTerrain(2).pit(2, -1.0), start, goal, NODES, true),
			"control: without the falling block the pit is escapable");

		// Gravel three above the feet would drop into that opened cell.
		FakeTerrain terrain = new FakeTerrain(2).pit(2, -1.0).falls(0, 2, 0);
		assertNull(Navigator.plan(terrain, start, goal, NODES, true));
	}

	@Test
	void lavaBesideBlocksDig() {
		// One-wide corridor, so the wall cannot be bypassed.
		BlockPos goal = new BlockPos(10, 1, 0);
		assertNotNull(Navigator.plan(new FakeTerrain(0).wall(5, 3, 5.0), START, goal, NODES, true),
			"control: without lava the wall is dug through");

		// Lava beside the feet and head cells of the wall: neither digging through
		// nor a dig-up step over the wall may open a cell next to it.
		FakeTerrain terrain = new FakeTerrain(0).wall(5, 3, 5.0).lava(5, 1, 1).lava(5, 2, 1);
		assertNull(Navigator.plan(terrain, START, goal, NODES, true));
	}

	@Test
	void namesBlockedTerrainWhenNothingReachesTheGoal() {
		// Unbreakable wall across the only corridor: the search runs out of open
		// nodes, so the honest reason is the terrain, not the budget.
		FakeTerrain terrain = new FakeTerrain(2).wall(5, 3, -1.0);
		assertNull(Navigator.plan(terrain, START, new BlockPos(10, 1, 0), NODES, true));
		assertTrue(Navigator.lastFailure().contains("no legal move"), Navigator.lastFailure());
	}

	@Test
	void namesTheUsedUpSearchBudget() {
		// A two-node budget cannot cross a five-block corridor, and the reply has
		// to say so — "unreachable" and "stopped looking" were the same string
		// before, so the agent retried goals that only needed a bigger budget.
		FakeTerrain terrain = new FakeTerrain(3).wall(5, 3, 5.0);
		assertNull(Navigator.plan(terrain, START, new BlockPos(10, 1, 0), 2, true));
		assertTrue(Navigator.lastFailure().contains("budget exhausted"), Navigator.lastFailure());
	}

	@Test
	void namesTheRangeLimit() {
		assertNull(Navigator.plan(new FakeTerrain(2), START, new BlockPos(500, 1, 0), NODES, true));
		assertTrue(Navigator.lastFailure().contains("planner stops at 128"), Navigator.lastFailure());
	}

	@Test
	void clearsTheFailureReasonOnSuccess() {
		assertNull(Navigator.plan(new FakeTerrain(2).wall(5, 3, -1.0), START, new BlockPos(10, 1, 0), NODES, true));
		assertTrue(!Navigator.lastFailure().isEmpty());
		assertNotNull(Navigator.plan(new FakeTerrain(2), START, new BlockPos(10, 1, 0), NODES, true));
		assertEquals("", Navigator.lastFailure());
	}

	@Test
	void shortGoalsGetTheLargerNodeBudget() {
		// 2026-12-07 08:25:50: a five-block move inside a cave exhausted the
		// 6000-node default. 2026-12-09: a straight 20-block desert walk did too,
		// so the default is now 30000 and short goals get twice that.
		assertTrue(Navigator.budgetFor(START, new BlockPos(5, 1, 0)) > 30000);
		assertEquals(30000, Navigator.budgetFor(START, new BlockPos(100, 1, 0)));
	}

	@Test
	void stepUpNeedsHeadroomInTheSourceColumn() {
		// A one-block step at x=1 (block on y=1, feet go to y=2) with an
		// unbreakable ceiling above the source column at (0,3,0): rising inside
		// the column is impossible, so that step must not be a planned edge.
		// Measured 2026-12-07 18:23 in the survival world: the same shape made
		// WalkTask retry an impossible waypoint for 57 s, twice.
		FakeTerrain blocked = new FakeTerrain(0).block(1, 1, 0, -1.0).block(0, 3, 0, -1.0);
		assertNull(Navigator.plan(blocked, START, new BlockPos(1, 2, 0), NODES, true));

		// Control: without the ceiling the same step is a legal move.
		FakeTerrain open = new FakeTerrain(0).block(1, 1, 0, -1.0);
		List<Navigator.Step> path = Navigator.plan(open, START, new BlockPos(1, 2, 0), NODES, true);
		assertNotNull(path);
		assertEquals(new BlockPos(1, 2, 0), path.get(path.size() - 1).feet());
	}
}
