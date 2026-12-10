package gg.kai.aibrain.bot.farming;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.HashSet;
import java.util.List;
import java.util.Set;

import net.minecraft.core.BlockPos;
import org.junit.jupiter.api.Test;

class FieldPlanTest {
	@Test
	void soilCellsRunInSnakeOrder() {
		FieldPlan plan = FieldPlan.of(601, 599, 603, 600, 100);
		List<BlockPos> cells = plan.soilCells();
		assertEquals(6, cells.size());
		assertEquals(new BlockPos(601, 100, 599), cells.get(0));
		// Row 1 left to right, row 2 right to left: a body crosses each row once.
		assertEquals(new BlockPos(603, 100, 599), cells.get(2));
		assertEquals(new BlockPos(603, 100, 600), cells.get(3));
		assertEquals(new BlockPos(601, 100, 600), cells.get(5));
	}

	@Test
	void cornersMayArriveInAnyOrder() {
		assertEquals(FieldPlan.of(601, 599, 603, 600, 100), FieldPlan.of(603, 600, 601, 599, 100));
	}

	@Test
	void standCellsSurroundTheFieldWithoutSteppingOnIt() {
		FieldPlan plan = FieldPlan.of(601, 599, 603, 600, 100);
		List<BlockPos> stand = plan.standCells();
		// One ring around a 3x2 field = 5x4 outer minus the 6 field cells = 14.
		assertEquals(14, stand.size());
		Set<BlockPos> soil = new HashSet<>(plan.soilCells());
		for (BlockPos cell : stand) {
			assertFalse(soil.contains(cell), "stand cell on the field: " + cell.toShortString());
		}
	}

	@Test
	void hydratedNowFollowsVanillaWaterRange() {
		FieldPlan plan = FieldPlan.of(601, 599, 603, 601, 100);
		// The lab setup's water strip: x=602, z=599..601, same level.
		FieldPlan.FluidLookup strip = (x, y, z) -> x == 602 && y == 100 && z >= 599 && z <= 601;
		assertTrue(plan.hydrated(strip));

		// Five blocks away is outside the vanilla hydration square.
		FieldPlan far = FieldPlan.of(607, 599, 609, 601, 100);
		assertFalse(far.hydrated(strip));

		// Water one level above counts too (FarmBlock checks y and y+1).
		FieldPlan.FluidLookup above = (x, y, z) -> x == 602 && y == 101 && z >= 599 && z <= 601;
		assertTrue(plan.hydrated(above));
	}

	@Test
	void fieldsLargerThanNineByNineAreRefused() {
		assertThrows(IllegalArgumentException.class, () -> FieldPlan.of(0, 0, 9, 3, 64));
	}
}
