package gg.kai.aibrain.bot.tasks;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * Measured 2026-12-08 (B1 rep 1): the bot sat in a 1x2 shaft at y=82 whose only
 * exit was coal ore. The flat 300 tick dig budget equals exactly the 15 s a
 * player needs to hand-mine coal ore (hardness 3), so the break never finished
 * and the walk failed with "dig timeout". The budget now follows the hardness.
 */
class WalkDigBudgetTest {
	@Test
	void coalOreGetsMoreThanTheOldFlatBudget() {
		assertTrue(WalkTask.digBudget(3.0) > 300, "coal ore must be diggable by hand");
	}

	@Test
	void dirtStaysAtTheFloor() {
		assertEquals(300, WalkTask.digBudget(0.5));
		assertEquals(300, WalkTask.digBudget(0.0));
	}

	@Test
	void harderBlocksGetProportionallyMoreUntilTheCap() {
		assertEquals(470, WalkTask.digBudget(4.5));   // deepslate ore by hand
		assertEquals(800, WalkTask.digBudget(50.0)); // capped: obsidian is not a path
	}

	@Test
	void unbreakableBlocksAreNotWaitedFor() {
		assertEquals(40, WalkTask.digBudget(-1.0));
	}
}
