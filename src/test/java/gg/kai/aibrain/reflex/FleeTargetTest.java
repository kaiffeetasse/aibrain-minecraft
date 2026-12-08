package gg.kai.aibrain.reflex;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertNull;

import org.junit.jupiter.api.Test;

/**
 * TOK-3 AC4: the flee direction must prefer "straight away", turn to the side
 * when the direct step is unsafe (cliff, wall) and report "boxed in" when no
 * direction is left — that is what triggers the pillar fallback.
 */
class FleeTargetTest {

	@Test
	void straightAwayWinsWhenSafe() {
		double[] dir = FleeTask.pickSafe(-1.0, 0.0, candidate -> true);
		assertNotNull(dir);
		assertEquals(-1.0, dir[0], 1.0e-9);
		assertEquals(0.0, dir[1], 1.0e-9);
	}

	@Test
	void turnsSidewaysWhenTheDirectStepIsACliff() {
		// Only the -90° turn is safe; straight, 34° and 69° all point at the cliff.
		double[] dir = FleeTask.pickSafe(-1.0, 0.0, candidate -> candidate[1] > 0.99);
		assertNotNull(dir);
		assertEquals(0.0, dir[0], 1.0e-3);
		assertEquals(1.0, dir[1], 1.0e-6);
	}

	@Test
	void returnsNullWhenBoxedIn() {
		assertNull(FleeTask.pickSafe(0.0, 1.0, candidate -> false));
	}

	@Test
	void degenerateAwayVectorStillYieldsAFirstCandidate() {
		double[] dir = FleeTask.pickSafe(0.0, 0.0, candidate -> true);
		assertNotNull(dir);
		assertEquals(1.0, dir[0], 1.0e-9);
		assertEquals(0.0, dir[1], 1.0e-9);
	}

	@Test
	void everyCandidateIsAUnitVector() {
		FleeTask.pickSafe(0.6, -0.8, candidate -> {
			assertEquals(1.0, Math.hypot(candidate[0], candidate[1]), 1.0e-9);
			return false;
		});
	}
}
