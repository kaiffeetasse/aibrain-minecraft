package gg.kai.aibrain.bot.tasks;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import net.minecraft.core.BlockPos;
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

	@Test
	void onlyDropsNearTheBrokenBlockBelongToTheBreak() {
		BlockPos target = new BlockPos(10, 70, 10);
		assertTrue(MineBlockTask.dropBelongsToBreak(10.5, 70.2, 10.5, target));
		assertTrue(MineBlockTask.dropBelongsToBreak(12.5, 70.5, 10.5, target));
		assertFalse(MineBlockTask.dropBelongsToBreak(14.5, 70.5, 10.5, target));
		assertFalse(MineBlockTask.dropBelongsToBreak(10.5, 76.5, 10.5, target));
	}
}
