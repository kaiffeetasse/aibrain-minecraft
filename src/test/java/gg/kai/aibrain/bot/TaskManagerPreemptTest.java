package gg.kai.aibrain.bot;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;

/**
 * TOK-3 AC1: a reflex pauses the running task exactly once and resumes it
 * exactly once; clear() empties the suspended stack as well.
 */
class TaskManagerPreemptTest {

	@AfterEach
	void cleanUp() {
		TaskManager.clear();
	}

	@Test
	void reflexPausesAndResumesTheInterruptedTaskOnce() {
		CountingTask work = new CountingTask("work");
		CountingTask reflex = new CountingTask("reflex");

		TaskManager.installCurrentForTest(work);
		TaskManager.preempt(reflex, "fight");
		assertTrue(TaskManager.inReflex());
		assertEquals(1, work.pauses);
		assertEquals(0, work.resumes);

		reflex.done = true;
		TaskManager.finishCurrent(null);
		assertEquals(1, work.resumes);
		assertEquals("work", TaskManager.active().status());
		assertFalse(TaskManager.inReflex(), "the work is running again, no reflex on the stack");

		work.done = true;
		TaskManager.finishCurrent(null);
		assertFalse(TaskManager.inReflex());
		assertNull(TaskManager.active());
		assertEquals(1, work.pauses);
		assertEquals(1, work.resumes);
	}

	@Test
	void aThirdReflexReplacesTheSecondAndKeepsTheOuterTask() {
		CountingTask work = new CountingTask("work");
		CountingTask first = new CountingTask("first");
		CountingTask second = new CountingTask("second");
		CountingTask third = new CountingTask("third");

		TaskManager.installCurrentForTest(work);
		TaskManager.preempt(first, "first");
		TaskManager.preempt(second, "second");
		assertEquals(0, first.cancels);
		TaskManager.preempt(third, "third");
		assertEquals(1, second.cancels, "the third reflex replaces the second");
		assertEquals(0, first.cancels);
		assertEquals(0, work.cancels);

		third.done = true;
		TaskManager.finishCurrent(null);
		assertEquals("first", TaskManager.active().status(), "the replaced reflex never comes back");
		assertTrue(TaskManager.inReflex());
		first.done = true;
		TaskManager.finishCurrent(null);
		assertEquals("work", TaskManager.active().status());
		assertFalse(TaskManager.inReflex());
		assertEquals(1, work.resumes);
	}

	@Test
	void clearDropsSuspendedWorkToo() {
		CountingTask work = new CountingTask("work");
		CountingTask reflex = new CountingTask("reflex");
		TaskManager.installCurrentForTest(work);
		TaskManager.preempt(reflex, "fight");

		assertTrue(TaskManager.clear());
		assertFalse(TaskManager.isBusy());
		assertFalse(TaskManager.inReflex());
		assertEquals(1, work.cancels);
		assertEquals(1, reflex.cancels);
		assertFalse(TaskManager.clear());
	}

	@Test
	void interruptCounterGrowsWithEveryReflex() {
		int before = TaskManager.interrupts();
		CountingTask work = new CountingTask("work");
		TaskManager.installCurrentForTest(work);
		TaskManager.preempt(new CountingTask("reflex"), "fight");
		assertEquals(before + 1, TaskManager.interrupts());
	}

	/** Minimal task that records the lifecycle calls. */
	private static final class CountingTask implements BotTask {
		private final String name;
		private int pauses;
		private int resumes;
		private int cancels;
		private boolean done;

		CountingTask(String name) {
			this.name = name;
		}

		@Override
		public void tick(AIBrainPlayer bot) {
		}

		@Override
		public boolean isDone() {
			return done;
		}

		@Override
		public String status() {
			return name;
		}

		@Override
		public void onPause(AIBrainPlayer bot) {
			pauses++;
		}

		@Override
		public void onResume(AIBrainPlayer bot) {
			resumes++;
		}

		@Override
		public void cancel(AIBrainPlayer bot) {
			cancels++;
		}
	}
}