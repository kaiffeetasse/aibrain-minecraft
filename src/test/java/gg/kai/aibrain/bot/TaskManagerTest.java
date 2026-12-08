package gg.kai.aibrain.bot;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;

/**
 * {@code /aibrain stop} must report what the task queue is doing, not the LLM
 * loop: macro skills run without the agent (KNOWN_ISSUES #26). These tests pin
 * the contract {@link TaskManager#clear()} gives the stop command.
 */
class TaskManagerTest {

	@AfterEach
	void cleanUp() {
		TaskManager.clear();
	}

	@Test
	void clearOnIdleQueueReportsNothingToStop() {
		TaskManager.clear();
		assertFalse(TaskManager.clear());
	}

	@Test
	void clearDropsQueuedWorkAndReportsIt() {
		TaskManager.submit(new RecordingTask());
		TaskManager.submit(new RecordingTask());
		assertTrue(TaskManager.isBusy());

		assertTrue(TaskManager.clear());
		assertFalse(TaskManager.isBusy());
		assertFalse(TaskManager.clear());
	}

	/** Minimal task: never finishes on its own. */
	private static final class RecordingTask implements BotTask {
		@Override
		public void tick(AIBrainPlayer bot) {
		}

		@Override
		public boolean isDone() {
			return false;
		}
	}
}
