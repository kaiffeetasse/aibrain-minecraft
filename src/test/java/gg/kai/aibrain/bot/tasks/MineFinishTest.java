package gg.kai.aibrain.bot.tasks;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

class MineFinishTest {
	@Test
	void finishesOnAirOnlyWhenNotCollecting() {
		assertTrue(MineBlockTask.finishBecauseAir(true, false));
	}

	@Test
	void keepsCollectingAfterOwnBreak() {
		assertFalse(MineBlockTask.finishBecauseAir(true, true));
	}

	@Test
	void solidBlockNeverFinishesOnAir() {
		assertFalse(MineBlockTask.finishBecauseAir(false, false));
		assertFalse(MineBlockTask.finishBecauseAir(false, true));
	}
}
