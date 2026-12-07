package gg.kai.aibrain.bot;

import org.junit.jupiter.api.Test;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;

class SwapBackTest {
	@Test
	void swapsBackpackAndHotbarStacksAgain() {
		// hotbar slot 2 holds the table after select(); the pickaxe sits in backpack slot 12
		List<String> slots = new ArrayList<>(Arrays.asList(new String[36]));
		slots.set(2, "empty-after-placing");
		slots.set(12, "pickaxe");
		CraftingHelper.swapSlots(slots::get, slots::set, 2, 12);
		assertEquals("pickaxe", slots.get(2));
		assertEquals("empty-after-placing", slots.get(12));
	}

	@Test
	void sameSlotIsLeftAlone() {
		List<String> slots = new ArrayList<>(List.of("a", "b"));
		CraftingHelper.swapSlots(slots::get, slots::set, 1, 1);
		assertEquals(List.of("a", "b"), slots);
	}
}
