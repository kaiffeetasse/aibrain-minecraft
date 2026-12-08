package gg.kai.aibrain.skill;

import net.minecraft.core.BlockPos;
import org.junit.jupiter.api.Test;

import java.util.HashMap;
import java.util.List;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * Tree detection on synthetic block maps (TOK-2 test plan): oak, 2×2 spruce and a
 * log house with persistent leaves that must not be felled.
 */
class TreeFellerTest {
	private static final String LOG = "minecraft:oak_log";
	private static final String SPRUCE = "minecraft:spruce_log";
	private static final String LEAVES = "minecraft:oak_leaves";

	private static final class MapBlocks implements TreeFeller.Blocks {
		final Map<BlockPos, String> ids = new HashMap<>();
		final Map<BlockPos, Boolean> leaves = new HashMap<>();

		void log(BlockPos pos, String id) {
			ids.put(pos, id);
		}

		void leaves(BlockPos pos, boolean persistent) {
			ids.put(pos, LEAVES);
			leaves.put(pos, persistent);
		}

		@Override
		public String id(BlockPos pos) {
			return ids.getOrDefault(pos, "minecraft:air");
		}

		@Override
		public Boolean leafPersistent(BlockPos pos) {
			return leaves.get(pos);
		}
	}

	private static boolean isLog(String id) {
		return id.endsWith("_log");
	}

	@Test
	void oakWithNaturalLeavesIsATree() {
		MapBlocks world = new MapBlocks();
		for (int y = 0; y < 5; y++) {
			world.log(new BlockPos(0, y, 0), LOG);
		}
		world.leaves(new BlockPos(2, 5, 0), false);
		assertTrue(TreeFeller.isNaturalTree(world, new BlockPos(0, 0, 0), TreeFellerTest::isLog));
	}

	@Test
	void oakCollectsEveryLogBottomUp() {
		MapBlocks world = new MapBlocks();
		for (int y = 0; y < 5; y++) {
			world.log(new BlockPos(0, y, 0), LOG);
		}
		List<BlockPos> logs = TreeFeller.collect(world, new BlockPos(0, 0, 0), TreeFellerTest::isLog);
		assertEquals(5, logs.size());
		for (int i = 1; i < logs.size(); i++) {
			assertTrue(logs.get(i - 1).getY() <= logs.get(i).getY(), "bottom-up order");
		}
	}

	@Test
	void twoByTwoSpruceCountsAllTrunkBlocks() {
		MapBlocks world = new MapBlocks();
		for (int x = 0; x < 2; x++) {
			for (int z = 0; z < 2; z++) {
				for (int y = 0; y < 3; y++) {
					world.log(new BlockPos(x, y, z), SPRUCE);
				}
			}
		}
		world.leaves(new BlockPos(3, 3, 0), false);
		List<BlockPos> logs = TreeFeller.collect(world, new BlockPos(0, 0, 0), TreeFellerTest::isLog);
		assertEquals(12, logs.size());
	}

	@Test
	void houseOfLogsWithPersistentLeavesIsNotATree() {
		MapBlocks world = new MapBlocks();
		for (int y = 0; y < 4; y++) {
			world.log(new BlockPos(0, y, 0), LOG);
		}
		world.leaves(new BlockPos(1, 2, 0), true);
		assertFalse(TreeFeller.isNaturalTree(world, new BlockPos(0, 0, 0), TreeFellerTest::isLog));
	}

	@Test
	void trunkWithoutLeavesIsNotATree() {
		MapBlocks world = new MapBlocks();
		for (int y = 0; y < 4; y++) {
			world.log(new BlockPos(0, y, 0), LOG);
		}
		assertFalse(TreeFeller.isNaturalTree(world, new BlockPos(0, 0, 0), TreeFellerTest::isLog));
	}

	@Test
	void logBelowMeansTheBaseIsNotTheLowestBlock() {
		MapBlocks world = new MapBlocks();
		for (int y = -2; y < 4; y++) {
			world.log(new BlockPos(0, y, 0), LOG);
		}
		world.leaves(new BlockPos(2, 4, 0), false);
		assertFalse(TreeFeller.isNaturalTree(world, new BlockPos(0, 0, 0), TreeFellerTest::isLog));
	}

	@Test
	void neighbouringTreeIsNotPartOfTheCollectedTree() {
		MapBlocks world = new MapBlocks();
		for (int y = 0; y < 4; y++) {
			world.log(new BlockPos(0, y, 0), LOG);
			world.log(new BlockPos(10, y, 0), LOG);
		}
		List<BlockPos> logs = TreeFeller.collect(world, new BlockPos(0, 0, 0), TreeFellerTest::isLog);
		assertEquals(4, logs.size());
	}

	@Test
	void naturalLeavesAreReported() {
		MapBlocks world = new MapBlocks();
		world.leaves(new BlockPos(1, 4, 0), false);
		assertTrue(TreeFeller.hasNaturalLeaves(world, new BlockPos(0, 0, 0)));
		MapBlocks placed = new MapBlocks();
		placed.leaves(new BlockPos(1, 4, 0), true);
		assertFalse(TreeFeller.hasNaturalLeaves(placed, new BlockPos(0, 0, 0)));
	}
}
