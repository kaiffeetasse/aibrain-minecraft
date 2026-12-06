package gg.kai.connector;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import net.minecraft.core.BlockPos;
import org.junit.jupiter.api.Test;

class DigGuardTest {
	private static final BlockPos FEET = new BlockPos(5, 1, 0);

	@Test
	void rejectedBreakAbortsAfterThreeAttempts() {
		DigGuard guard = new DigGuard();
		assertTrue(guard.tryDig(FEET));
		assertTrue(guard.tryDig(FEET));
		assertTrue(guard.tryDig(FEET));
		assertFalse(guard.tryDig(FEET), "fourth dig of a block that keeps coming back must abort");
	}

	@Test
	void enteringTheStepClearsItsBlocks() {
		DigGuard guard = new DigGuard();
		for (int i = 0; i < 3; i++) {
			guard.tryDig(FEET);
			guard.tryDig(FEET.above());
		}
		guard.entered(FEET);
		assertTrue(guard.tryDig(FEET));
		assertTrue(guard.tryDig(FEET.above()));
	}

	@Test
	void countsArePerBlock() {
		DigGuard guard = new DigGuard();
		for (int i = 0; i < 3; i++) {
			guard.tryDig(FEET);
		}
		assertTrue(guard.tryDig(FEET.east()));
	}

	@Test
	void resetClearsAllCounts() {
		DigGuard guard = new DigGuard();
		for (int i = 0; i < 3; i++) {
			guard.tryDig(FEET);
		}
		guard.reset();
		assertTrue(guard.tryDig(FEET));
	}
}
