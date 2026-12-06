package gg.kai.connector;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.HashMap;
import java.util.List;
import java.util.Map;

import net.minecraft.core.BlockPos;
import org.junit.jupiter.api.Test;

class PathfinderTest {
	private static final BlockPos START = new BlockPos(0, 1, 0);

	/**
	 * Corridor world: unbreakable ground at y=0 for x in [-2, 20] and |z| <= halfWidth,
	 * nothing outside it (so there is no detour around the corridor), plus extra solid
	 * blocks with their break cost.
	 */
	private static final class FakeTerrain implements Terrain {
		private final int halfWidth;
		private final Map<BlockPos, Double> blocks = new HashMap<>();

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

		private boolean ground(BlockPos p) {
			return p.getY() == 0 && p.getX() >= -2 && p.getX() <= 20 && Math.abs(p.getZ()) <= halfWidth;
		}

		@Override
		public boolean passable(BlockPos p) {
			return !ground(p) && !blocks.containsKey(p);
		}

		@Override
		public boolean supported(BlockPos p) {
			return !passable(p);
		}

		@Override
		public double breakCost(BlockPos p) {
			if (ground(p)) {
				return -1.0;
			}
			return blocks.getOrDefault(p, 0.0);
		}
	}

	private static long digSteps(List<Pathfinder.Step> path) {
		return path.stream().filter(step -> !step.dig().isEmpty()).count();
	}

	@Test
	void straightLineNoDig() {
		BlockPos goal = new BlockPos(10, 1, 0);
		List<Pathfinder.Step> path = Pathfinder.find(new FakeTerrain(2), START, goal, 256);

		assertNotNull(path);
		assertEquals(11, path.size());
		assertEquals(START, path.get(0).feet());
		assertEquals(goal, path.get(path.size() - 1).feet());
		assertEquals(0, digSteps(path));
	}

	@Test
	void wallForcesDig() {
		FakeTerrain terrain = new FakeTerrain(2).wall(5, 3, 5.0);
		List<Pathfinder.Step> path = Pathfinder.find(terrain, START, new BlockPos(10, 1, 0), 256);

		assertNotNull(path);
		assertEquals(1, digSteps(path));
		Pathfinder.Step dig = path.stream().filter(step -> !step.dig().isEmpty()).findFirst().orElseThrow();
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
		List<Pathfinder.Step> path = Pathfinder.find(terrain, START, new BlockPos(10, 1, 0), 256);

		assertNotNull(path);
		assertEquals(0, digSteps(path));
		assertTrue(path.stream().anyMatch(step -> step.feet().equals(new BlockPos(5, 1, 2))));
	}

	@Test
	void unbreakableBlocks() {
		FakeTerrain terrain = new FakeTerrain(2).wall(5, 3, -1.0);
		assertNull(Pathfinder.find(terrain, START, new BlockPos(10, 1, 0), 256));
	}

	@Test
	void goalInsideBlock() {
		// A two-block tree trunk; the requested goal is the trunk's bottom block.
		BlockPos trunk = new BlockPos(10, 1, 0);
		FakeTerrain terrain = new FakeTerrain(3).block(10, 1, 0, 5.0).block(10, 2, 0, 5.0);
		List<Pathfinder.Step> path = Pathfinder.find(terrain, START, trunk, 256);

		assertNotNull(path);
		BlockPos end = path.get(path.size() - 1).feet();
		assertTrue(end.distManhattan(trunk) <= 1, "ends next to the trunk, was " + end);
		assertTrue(path.stream().noneMatch(step -> step.dig().contains(trunk)
			|| step.dig().contains(trunk.above())), "must not dig into the goal block");
	}
}
