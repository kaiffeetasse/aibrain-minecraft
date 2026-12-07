package gg.kai.aibrain.bot.tasks;

import net.minecraft.core.BlockPos;
import org.junit.jupiter.api.Test;

import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * BOT-1: the body must end up in the goal cell, not one cell next to it.
 * Measured 2026-12-06: shelter-night "passed" and failed by turns because the
 * body stopped at z=-31.06 — the doorway cell (floor -31) — while the check and
 * the task both mean the middle cell (floor -32).
 */
class WalkArrivalTest {
	private static final BlockPos GOAL = new BlockPos(96, 137, -32);

	@Test
	void goalsCellIsInside() {
		assertTrue(WalkTask.inGoalCell(96.5, 137.0, -31.9, GOAL));
	}

	/**
	 * The measured failure: -30.94 floors to -31, the doorway cell, one cell
	 * south of the goal. -31.06 floors to -32 and was the passing case — the
	 * half block between them decided the scenario.
	 */
	@Test
	void doorwayCellIsNotInside() {
		assertFalse(WalkTask.inGoalCell(96.5, 137.0, -30.94, GOAL));
		assertTrue(WalkTask.inGoalCell(96.5, 137.0, -31.06, GOAL));
	}

	@Test
	void edgeOfTheGoalCellIsStillInside() {
		assertTrue(WalkTask.inGoalCell(96.9, 137.0, -31.9, GOAL));
		assertTrue(WalkTask.inGoalCell(96.0, 137.0, -32.0, GOAL));
	}

	@Test
	void heightToleranceIsOneBlock() {
		assertTrue(WalkTask.inGoalCell(96.5, 138.0, -31.5, GOAL));
		assertTrue(WalkTask.inGoalCell(96.5, 136.0, -31.5, GOAL));
		assertFalse(WalkTask.inGoalCell(96.5, 139.0, -31.5, GOAL));
	}

	/** Two shells of the same box: the middle roof cell comes after every corner. */
	@Test
	void roofIsPlacedFromTheRimInwards() {
		List<BlockPos> order = BuildBoxTask.buildOrder(0, 2, 0, 2, 0, 2, true, "");
		assertEquals(26, order.size());
		assertTrue(order.indexOf(new BlockPos(1, 2, 1)) > order.indexOf(new BlockPos(0, 2, 0)));
		assertTrue(order.indexOf(new BlockPos(1, 2, 1)) > order.indexOf(new BlockPos(2, 2, 2)));
		assertTrue(order.indexOf(new BlockPos(1, 2, 2)) > order.indexOf(new BlockPos(0, 2, 2)));
	}

	@Test
	void lowerLayersStartInTheMiddle() {
		List<BlockPos> order = BuildBoxTask.buildOrder(0, 2, 0, 2, 0, 2, true, "");
		// Bottom layer: the middle cell first, so the bot does not walk a ring.
		assertEquals(new BlockPos(1, 0, 1), order.get(0));
		// Layers stay in order: every cell of y=0 before every cell of y=1.
		assertTrue(order.indexOf(new BlockPos(1, 0, 0)) < order.indexOf(new BlockPos(1, 1, 0)));
	}

	/** 3x4x3 with a south door: 34 shell cells minus the four doorway cells. */
	@Test
	void doorwayCellsAreLeftOut() {
		List<BlockPos> order = BuildBoxTask.buildOrder(0, 2, 0, 3, 0, 2, true, "s");
		assertEquals(30, order.size());
		assertFalse(order.contains(new BlockPos(1, 1, 2)));
		assertFalse(order.contains(new BlockPos(2, 1, 2)));
		assertFalse(order.contains(new BlockPos(1, 2, 2)));
		assertFalse(order.contains(new BlockPos(2, 2, 2)));
	}

	@Test
	void interiorFeetIsOneAboveTheFloorLayer() {
		assertEquals(new BlockPos(1, 1, 1), BuildBoxTask.interiorFeet(0, 2, 0, 0, 2));
		assertEquals(new BlockPos(96, 137, -31), BuildBoxTask.interiorFeet(95, 97, 136, -32, -30) /* 3x3 floor at y=136 */);
	}
}
