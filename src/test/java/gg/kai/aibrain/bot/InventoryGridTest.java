package gg.kai.aibrain.bot;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

class InventoryGridTest {
	@Test
	void gridsUpToTwoByTwoFitTheInventory() {
		assertTrue(CraftingHelper.fitsInventoryGrid(2, 2));
		assertTrue(CraftingHelper.fitsInventoryGrid(1, 2));
		assertTrue(CraftingHelper.fitsInventoryGrid(2, 1));
		assertTrue(CraftingHelper.fitsInventoryGrid(1, 1));
	}

	@Test
	void largerGridsNeedATable() {
		assertFalse(CraftingHelper.fitsInventoryGrid(1, 3));
		assertFalse(CraftingHelper.fitsInventoryGrid(3, 1));
		assertFalse(CraftingHelper.fitsInventoryGrid(2, 3));
		assertFalse(CraftingHelper.fitsInventoryGrid(3, 3));
	}
}
