package gg.kai.aibrain.util;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

class ReachRuleTest {

	/** Standing on the waypoint cell centre. */
	@Test
	void bodyOnWaypointIsReached() {
		assertTrue(ReachRule.isReached(104.5, 143.0, -32.5, 104.5, 143.0, -32.5));
	}

	/** Half a block off the centre is still the same cell. */
	@Test
	void halfBlockAsideIsReached() {
		assertTrue(ReachRule.isReached(104.5, 143.0, -32.5, 104.0, 143.0, -32.5));
	}

	/**
	 * The regression from 2026-12-07 06:22:32: a body 1.5 blocks below a surface
	 * waypoint must NOT consume it. The old 1.2 tolerance let it pass, the walk
	 * burned through the whole path and "arrived" at a goal it never touched.
	 */
	@Test
	void bodyBelowWaypointIsNotReached() {
		assertFalse(ReachRule.isReached(104.5, 143.0, -32.5, 104.1, 141.5, -32.5));
		assertFalse(ReachRule.isReached(118.5, 134.0, -10.5, 119.1, 133.0, -9.5));
	}

	/**
	 * Half a block short is a body mid-jump, not an arrival: measured
	 * 2026-12-07 07:01:51, "arrived" at pos 602.5,101.5 for goal 602,102,603.
	 */
	@Test
	void bodyHalfBlockBelowGoalIsNotReached() {
		assertFalse(ReachRule.isReached(602.5, 102.0, 603.5, 602.5, 101.5, 603.5));
	}

	/** A body one block above the waypoint has not descended to it yet either. */
	@Test
	void bodyAboveWaypointIsNotReached() {
		assertFalse(ReachRule.isReached(98.5, 141.0, -37.5, 98.5, 143.0, -37.5));
	}
}
