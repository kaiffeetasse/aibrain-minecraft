package gg.kai.aibrain.agent;

import com.google.gson.JsonArray;
import com.google.gson.JsonObject;
import com.google.gson.JsonParser;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

/** WEB-3 3a: {@code aibrain live} shape and the 3500-byte cap. */
class LiveJsonTest {

	private static JsonObject botWithInventory(int stacks) {
		JsonObject bot = new JsonObject();
		JsonArray pos = new JsonArray();
		pos.add(10.5);
		pos.add(64.0);
		pos.add(-3.25);
		bot.add("pos", pos);
		bot.addProperty("dimension", "minecraft:overworld");
		bot.addProperty("health", 20.0);
		bot.addProperty("food", 18);
		bot.addProperty("held", "minecraft:iron_axe");
		bot.addProperty("gamemode", "survival");
		JsonObject inventory = new JsonObject();
		for (int index = 0; index < stacks; index++) {
			inventory.addProperty("minecraft:test_item_" + index, index + 1);
		}
		bot.add("inventory", inventory);
		return bot;
	}

	@Test
	void idleSnapshotHasNoTaskAndNoBot() {
		JsonObject json = LiveJson.build("idle", "idle", "agent idle", null, "", "command", 0, 200, null,
			null, null, null, 7);
		JsonObject parsed = JsonParser.parseString(json.toString()).getAsJsonObject();
		assertEquals(1, parsed.get("v").getAsInt());
		assertEquals(7, parsed.get("eventSeq").getAsLong());
		assertTrue(parsed.getAsJsonObject("agent").get("task").isJsonNull());
		assertTrue(parsed.get("bot").isJsonNull());
		assertEquals(0, parsed.getAsJsonArray("queue").size());
	}

	@Test
	void runningSnapshotCarriesTaskProgress() {
		JsonObject json = LiveJson.build("acting", "acting: gather_wood", "agent running: chop",
			"20261209-101500-3f2a", "chop 2 logs", "web", 3, 200, "2026-12-09T10:15:00",
			botWithInventory(2), null, null, 42);
		JsonObject task = json.getAsJsonObject("agent").getAsJsonObject("task");
		assertEquals("chop 2 logs", task.get("text").getAsString());
		assertEquals(3, task.get("step").getAsInt());
		assertEquals("web", task.get("source").getAsString());
		assertEquals(20.0, json.getAsJsonObject("bot").get("health").getAsDouble());
	}

	@Test
	void oversizedInventoryIsTrimmedUntilTheAnswerFits() {
		JsonObject bot = botWithInventory(400);
		JsonObject json = LiveJson.build("idle", "idle", "", null, "", "command", 0, 200, null,
			bot, null, null, 1);
		assertTrue(LiveJson.size(json) > LiveJson.MAX_BYTES);
		JsonObject fitted = LiveJson.fit(json);
		assertTrue(LiveJson.size(fitted) <= LiveJson.MAX_BYTES);
		assertTrue(fitted.get("truncated").getAsBoolean());
	}

	@Test
	void smallSnapshotsStayUntouched() {
		JsonObject json = LiveJson.build("idle", "idle", "", null, "", "command", 0, 200, null,
			botWithInventory(3), null, null, 1);
		JsonObject fitted = LiveJson.fit(json);
		assertFalse(fitted.has("truncated"));
		assertEquals(3, fitted.getAsJsonObject("bot").getAsJsonObject("inventory").size());
	}
}
