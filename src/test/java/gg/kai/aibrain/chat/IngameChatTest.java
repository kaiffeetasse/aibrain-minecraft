package gg.kai.aibrain.chat;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;

import org.junit.jupiter.api.Test;

/** Die Chat-Erkennung ist reine String-Logik und hier ohne Server geprüft. */
class IngameChatTest {
	@Test
	void namePrefixStartsTask() {
		assertEquals("hole 5 Holz", IngameChat.taskFrom("AIBrain hole 5 Holz", "AIBrain"));
		assertEquals("hole 5 Holz", IngameChat.taskFrom("aibrain hole 5 Holz", "AIBrain"));
	}

	@Test
	void colonAndCommaAreSeparators() {
		assertEquals("baue ein Haus", IngameChat.taskFrom("AIBrain: baue ein Haus", "AIBrain"));
		assertEquals("baue ein Haus", IngameChat.taskFrom("AIBrain, baue ein Haus", "AIBrain"));
	}

	@Test
	void bangFormWorks() {
		assertEquals("mine 3 stone", IngameChat.taskFrom("!ai mine 3 stone", "AIBrain"));
		assertEquals("mine 3 stone", IngameChat.taskFrom("!AIBrain mine 3 stone", "AIBrain"));
	}

	@Test
	void bareNameIsNotATask() {
		assertNull(IngameChat.taskFrom("AIBrain", "AIBrain"));
		assertNull(IngameChat.taskFrom("AIBrain:", "AIBrain"));
		assertNull(IngameChat.taskFrom("   ", "AIBrain"));
	}

	@Test
	void otherChatIsIgnored() {
		assertNull(IngameChat.taskFrom("hallo zusammen", "AIBrain"));
		assertNull(IngameChat.taskFrom("AIBrainer sind toll", "AIBrain"));
		assertNull(IngameChat.taskFrom("!air hole holz", "AIBrain"));
	}

	@Test
	void longTasksAreCut() {
		String longTask = "x".repeat(IngameChat.MAX_TASK + 50);
		assertEquals(IngameChat.MAX_TASK, IngameChat.taskFrom("AIBrain " + longTask, "AIBrain").length());
	}
}
