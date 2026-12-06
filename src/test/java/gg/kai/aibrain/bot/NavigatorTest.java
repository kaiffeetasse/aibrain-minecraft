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
			return false;
		}

		@Override
		public double breakCost(BlockPos p) {
			if (ground(p)) {
				return -1.0;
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
}
