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

	@Test
	void deathNoticeIsInTheSameRequest() {
		java.util.List<JsonObject> history = new java.util.ArrayList<>();
		history.add(msg("system", "sys"));
		history.add(msg("user", "task"));
		history.add(msg("assistant", "ok"));
		String notice = AgentController.deathResult("Bob was slain by Zombie", 0.5, 67.0, 0.5);
		com.google.gson.JsonArray request = AgentController.buildRequest(history, notice, 40);
		JsonObject last = request.get(request.size() - 1).getAsJsonObject();
		assertEquals("user", last.get("role").getAsString());
		assertTrue(last.get("content").getAsString().startsWith("[event] "));
		assertTrue(last.get("content").getAsString().contains("\"died\":true"));
		assertEquals(4, history.size());
	}

	@Test
	void noNoticeLeavesRequestUntouched() {
		java.util.List<JsonObject> history = new java.util.ArrayList<>();
		history.add(msg("system", "sys"));
		history.add(msg("user", "task"));
		assertEquals(2, AgentController.buildRequest(history, null, 40).size());
		assertEquals(2, history.size());
	}

	private static JsonObject msg(String role, String content) {
		JsonObject json = new JsonObject();
		json.addProperty("role", role);
		json.addProperty("content", content);
		return json;
	}
}
