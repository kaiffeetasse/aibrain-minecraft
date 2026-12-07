package gg.kai.aibrain.bot;

import net.minecraft.core.BlockPos;
import org.junit.jupiter.api.Test;

import java.util.function.Predicate;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;

class TableSpotTest {
	private static final BlockPos FEET = new BlockPos(0, 64, 0);

	private static final Predicate<BlockPos> FLAT_SOLID = pos -> pos.getY() < 64;
	private static final Predicate<BlockPos> FLAT_PASSABLE = pos -> pos.getY() >= 64;

	@Test
	void flatGroundPicksPlusX() {
		assertEquals(new BlockPos(1, 64, 0), CraftingHelper.chooseTableSpot(FEET, FLAT_PASSABLE, FLAT_SOLID));
	}

	@Test
	void blockedPlusXFallsBackToMinusX() {
		Predicate<BlockPos> passable = pos -> !pos.equals(new BlockPos(1, 64, 0)) && pos.getY() >= 64;
		assertEquals(new BlockPos(-1, 64, 0), CraftingHelper.chooseTableSpot(FEET, passable, FLAT_SOLID));
	}

	@Test
	void neighboursWithoutFloorFallBackToDiagonal() {
		Predicate<BlockPos> solid = pos -> pos.equals(new BlockPos(1, 63, 1));
		assertEquals(new BlockPos(1, 64, 1), CraftingHelper.chooseTableSpot(FEET, FLAT_PASSABLE, solid));
	}

	@Test
	void nothingValidReturnsNull() {
		assertNull(CraftingHelper.chooseTableSpot(FEET, pos -> true, pos -> false));
	}
}
