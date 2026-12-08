package gg.kai.aibrain.bot.tasks;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import net.minecraft.core.BlockPos;
import org.junit.jupiter.api.Test;

/**
 * Geometry of the pillar (TOK-2 step 2b): a column only helps for logs above the
 * feet and within three blocks horizontally, because it grows in the bot's cell.
 */
class ColumnReachTest {
	@Test
	void logDirectlyAboveIsWorthAPillar() {
		assertTrue(GatherWoodTask.columnCanReach(new BlockPos(10, 100, 10), new BlockPos(11, 118, 11)));
	}

	@Test
	void threeBlocksSidewaysStillCounts() {
		assertTrue(GatherWoodTask.columnCanReach(new BlockPos(10, 100, 10), new BlockPos(13, 105, 10)));
		assertTrue(GatherWoodTask.columnCanReach(new BlockPos(10, 100, 10), new BlockPos(10, 105, 7)));
	}

	@Test
	void fourBlocksSidewaysIsOutOfTheColumn() {
		assertFalse(GatherWoodTask.columnCanReach(new BlockPos(10, 100, 10), new BlockPos(14, 105, 10)));
		assertFalse(GatherWoodTask.columnCanReach(new BlockPos(10, 100, 10), new BlockPos(10, 105, 6)));
	}

	@Test
	void logAtOrBelowTheFeetIsNoPillarCase() {
		assertFalse(GatherWoodTask.columnCanReach(new BlockPos(10, 100, 10), new BlockPos(10, 100, 10)));
		assertFalse(GatherWoodTask.columnCanReach(new BlockPos(10, 100, 10), new BlockPos(10, 90, 10)));
	}
}
