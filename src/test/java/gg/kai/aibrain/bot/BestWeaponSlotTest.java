package gg.kai.aibrain.bot;

import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class BestWeaponSlotTest {
	@Test
	void picksHighestDamage() {
		double[] damage = new double[36];
		damage[1] = 4;
		damage[2] = 6;
		assertEquals(2, BlockBreaker.bestWeaponSlot(damage, new boolean[36]));
	}

	@Test
	void skipsSwordWithOneDurabilityLeft() {
		double[] damage = new double[36];
		damage[1] = 4;
		damage[2] = 6;
		boolean[] spent = new boolean[36];
		spent[2] = true;
		assertEquals(1, BlockBreaker.bestWeaponSlot(damage, spent));
	}

	@Test
	void backpackSlotCanWin() {
		double[] damage = new double[36];
		damage[20] = 7;
		assertEquals(20, BlockBreaker.bestWeaponSlot(damage, new boolean[36]));
	}

	@Test
	void nothingBeatsHandGivesMinusOne() {
		assertEquals(-1, BlockBreaker.bestWeaponSlot(new double[36], new boolean[36]));
	}
}
