package gg.kai.aibrain.agent;

import com.google.gson.JsonObject;
import com.google.gson.JsonParser;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

class BotDeathTest {
	@Test
	void waitsWhileRespawnPendingWithinTenSeconds() {
		assertEquals(AgentController.MissingBot.WAIT, AgentController.onMissingBot(true, 0));
		assertEquals(AgentController.MissingBot.WAIT, AgentController.onMissingBot(true, 10_000));
	}

	@Test
	void failsAfterTenSecondsOrWithoutRespawn() {
		assertEquals(AgentController.MissingBot.FAIL, AgentController.onMissingBot(true, 10_001));
		assertEquals(AgentController.MissingBot.FAIL, AgentController.onMissingBot(false, 0));
	}

	@Test
	void deathResultIsJsonWithMessageAndPosition() {
		JsonObject json = JsonParser.parseString(
			AgentController.deathResult("Bob was slain by Zombie", 0.5, 67.0, 0.5)).getAsJsonObject();
		assertFalse(json.get("ok").getAsBoolean());
		assertTrue(json.get("died").getAsBoolean());
		String error = json.get("error").getAsString();
		assertTrue(error.contains("slain by Zombie"));
		assertTrue(error.contains("0.5, 67.0, 0.5"));
	}

	@Test
	void quoteInMessageStaysValidJson() {
		JsonObject json = JsonParser.parseString(
			AgentController.deathResult("Bob \"the Great\" died", 1, 2, 3)).getAsJsonObject();
		assertTrue(json.get("error").getAsString().contains("\"the Great\""));
	}
}
