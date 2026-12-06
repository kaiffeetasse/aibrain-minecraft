package gg.kai.aibrain.bot;

import org.junit.jupiter.api.Test;

import java.util.OptionalDouble;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class StepResolveTest {
	@Test
	void freeStepStaysLevel() {
		OptionalDouble y = BotActions.resolveStepY(66.0, 66.0, v -> true);
		assertEquals(66.0, y.getAsDouble());
	}

	@Test
	void blockedWithTargetAboveStepsUp() {
		OptionalDouble y = BotActions.resolveStepY(66.0, 67.0, v -> v > 66.5);
		assertEquals(67.0, y.getAsDouble());
	}

	@Test
	void blockedWithTargetLevelRefuses() {
		OptionalDouble y = BotActions.resolveStepY(66.0, 66.0, v -> v > 66.5);
		assertTrue(y.isEmpty());
	}

	@Test
	void blockedAboveTooRefuses() {
		OptionalDouble y = BotActions.resolveStepY(66.0, 67.0, v -> false);
		assertTrue(y.isEmpty());
	}
}
