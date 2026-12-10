package gg.kai.aibrain.bot;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

/**
 * The agent-facing craft tool counts *result items*; the planner counts craft
 * operations. One log yields 4 planks, so "craft 4 planks" has to be one
 * operation — not four, which consumed all three logs and left nothing to
 * smelt in the 2026-12-09 charcoal-torch lab run.
 */
class CraftCountTest {
	@Test
	void singleYieldNeedsOneOperationPerItem() {
		assertEquals(4, CraftingHelper.craftsNeeded(4, 1));
	}

	@Test
	void fourPlanksNeedOneLog() {
		assertEquals(1, CraftingHelper.craftsNeeded(4, 4));
	}

	@Test
	void eightPlanksNeedTwoLogs() {
		assertEquals(2, CraftingHelper.craftsNeeded(8, 4));
	}

	@Test
	void partialStackRoundsUp() {
		assertEquals(2, CraftingHelper.craftsNeeded(5, 4));
	}

	@Test
	void unknownYieldFallsBackToItemCount() {
		assertEquals(3, CraftingHelper.craftsNeeded(3, 0));
	}
}
