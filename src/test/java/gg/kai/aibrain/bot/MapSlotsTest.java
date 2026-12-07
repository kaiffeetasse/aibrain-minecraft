package gg.kai.aibrain.bot;

import it.unimi.dsi.fastutil.ints.IntList;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertNull;

class MapSlotsTest {
	@Test
	void shapelessThreeIngredientsFitTwoByTwo() {
		int[] mapping = CraftingHelper.mapSlots(IntList.of(0, 1, 2), 3, 2, 2, true);
		assertNotNull(mapping);
		assertArrayEquals(new int[] {0, 1, 2, -1}, mapping);
	}

	@Test
	void shapedOneByThreeDoesNotFitTwoByTwo() {
		assertNull(CraftingHelper.mapSlots(IntList.of(0, 1, 2), 3, 2, 2, false));
	}

	@Test
	void shapedOneByThreeFitsThreeByThree() {
		assertNotNull(CraftingHelper.mapSlots(IntList.of(0, 1, 2), 3, 3, 3, false));
	}
}
