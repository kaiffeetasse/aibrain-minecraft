package gg.kai.aibrain.bot;

import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.Arrays;
import org.junit.jupiter.api.Test;

class BareHandSlotTest {
	private static boolean[] all(boolean v) {
		boolean[] a = new boolean[9];
		Arrays.fill(a, v);
		return a;
	}

	@Test
	void heldSwordWithEmptySlotPicksTheEmptySlot() {
		boolean[] empty = all(false);
		boolean[] damageable = all(true);
		empty[3] = true;
		damageable[3] = false;
		assertEquals(3, BlockBreaker.bareHandSlot(0, empty, damageable));
	}

	@Test
	void emptyHeldSlotStays() {
		boolean[] empty = all(false);
		boolean[] damageable = all(true);
		empty[2] = true;
		damageable[2] = false;
		assertEquals(2, BlockBreaker.bareHandSlot(2, empty, damageable));
	}

	@Test
	void heldNonDamageableItemStays() {
		boolean[] empty = all(false);
		boolean[] damageable = all(true);
		damageable[4] = false;
		assertEquals(4, BlockBreaker.bareHandSlot(4, empty, damageable));
	}

	@Test
	void fullHotbarUsesFirstNonDamageableItem() {
		boolean[] empty = all(false);
		boolean[] damageable = all(true);
		damageable[5] = false;
		assertEquals(5, BlockBreaker.bareHandSlot(0, empty, damageable));
	}

	@Test
	void allDamageableGivesMinusOne() {
		assertEquals(-1, BlockBreaker.bareHandSlot(0, all(false), all(true)));
	}
}
