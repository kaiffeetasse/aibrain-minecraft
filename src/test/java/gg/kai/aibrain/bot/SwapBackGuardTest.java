package gg.kai.aibrain.bot;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

class SwapBackGuardTest {
	@Test
	void noSwapWhenSelectNeverRan() {
		// spot == null path: nothing moved, the held item must stay
		assertFalse(CraftingHelper.shouldSwapBack(false, 0, 12));
	}

	@Test
	void swapWhenTableCameFromBackpack() {
		assertTrue(CraftingHelper.shouldSwapBack(true, 0, 12));
	}

	@Test
	void noSwapWhenTableWasInHotbar() {
		assertFalse(CraftingHelper.shouldSwapBack(true, 0, 5));
	}
}
