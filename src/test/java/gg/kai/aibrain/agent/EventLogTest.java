package gg.kai.aibrain.agent;

import com.google.gson.JsonObject;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;

import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

/** WEB-3 3a: the event ring buffer the web hub polls. */
class EventLogTest {

	@AfterEach
	void reset() {
		EventLog.clear();
	}

	@Test
	void recordsIncreasingSequenceAndReturnsOnlyNewerEvents() {
		EventLog.record("task_started", "first");
		EventLog.record("tool_call", "second");
		long third = EventLog.record("task_finished", "third");

		assertEquals(3, third);
		List<JsonObject> newer = EventLog.since(1, 100);
		assertEquals(2, newer.size());
		assertEquals("tool_call", newer.get(0).get("type").getAsString());
		assertEquals("third", newer.get(1).getAsJsonObject("data").get("text").getAsString());
		assertEquals(3, EventLog.lastSeq());
	}

	@Test
	void keepsOnlyTheLastCapacityEvents() {
		for (int index = 0; index < EventLog.CAPACITY + 25; index++) {
			EventLog.record("tool_call", "call " + index);
		}
		assertEquals(EventLog.CAPACITY, EventLog.size());
		assertEquals(EventLog.CAPACITY + 25, EventLog.lastSeq());
		List<JsonObject> all = EventLog.since(0, 100);
		assertEquals(100, all.size(), "limit is capped at 100");
		// 525 events, 500 kept: the oldest 25 are gone, seq 26 is the first one left.
		assertEquals(426, all.get(0).get("seq").getAsLong());
	}

	@Test
	void clampsLimitAndSkipsEverythingWhenNothingIsNew() {
		EventLog.record("task_started", "only");
		assertEquals(1, EventLog.since(0, 0).size());
		assertTrue(EventLog.since(1, 100).isEmpty());
	}

	@Test
	void clipsLongArgumentsToThreeHundredCharacters() {
		String longText = "x".repeat(2000);
		String clipped = EventLog.clip(longText);
		assertEquals(EventLog.CLIP, clipped.length());
		assertTrue(clipped.endsWith("..."));
		assertEquals("a b", EventLog.clip("a\nb"));
	}
}
