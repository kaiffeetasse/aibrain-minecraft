package gg.kai.aibrain.agent;

import org.junit.jupiter.api.Test;

import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

/** BIZ-2: presets parse, roles narrow the registry and nothing silently falls back. */
class RolePresetTest {

	@Test
	void bundledPresetsAreReadableAndDistinct() {
		for (String id : List.of("lumberjack", "miner", "builder")) {
			String json = RolePreset.readBundled(id);
			assertNotNull(json, "missing bundled preset " + id);
			RolePreset preset = RolePreset.parse(id, json);
			assertEquals(id, preset.id());
			assertFalse(preset.displayName().isBlank());
			assertFalse(preset.prompt().isBlank());
			assertFalse(preset.can().isEmpty());
			assertFalse(preset.cannot().isEmpty());
			assertTrue(preset.tools().contains("finish"), id + " must always be able to finish");
		}
	}

	@Test
	void lumberjackCannotBuildAndMinerCannotFell() {
		RolePreset lumberjack = RolePreset.parse("lumberjack", RolePreset.readBundled("lumberjack"));
		assertFalse(lumberjack.tools().contains("place_block"));
		assertFalse(lumberjack.tools().contains("build_box"));
		assertFalse(lumberjack.tools().contains("attack"));
		assertTrue(lumberjack.tools().contains("gather_wood"));

		RolePreset miner = RolePreset.parse("miner", RolePreset.readBundled("miner"));
		assertFalse(miner.tools().contains("gather_wood"));
		assertTrue(miner.tools().contains("mine_resource"));
	}

	@Test
	void filteredRegistryOnlyRegistersTheAllowlist() {
		ToolRegistry full = new ToolRegistry();
		full.register(stub("gather_wood"));
		full.register(stub("place_block"));
		full.register(stub("finish"));

		ToolRegistry role = full.filtered(List.of("gather_wood", "finish", "no_such_tool"));
		assertEquals(2, role.size());
		assertNotNull(role.get("gather_wood"));
		assertNotNull(role.get("finish"));
		// AC1: out of role = not registered at all, so the schema list cannot
		// offer it and a direct call cannot run it.
		assertEquals(null, role.get("place_block"));
		assertEquals(3, full.size());
	}

	@Test
	void emptyToolsIsRejectedInsteadOfAFreeForAll() {
		IllegalArgumentException error = assertThrows(IllegalArgumentException.class,
			() -> RolePreset.parse("broken", "{\"id\":\"broken\",\"tools\":[]}"));
		assertTrue(error.getMessage().contains("tools[] is empty"));
	}

	@Test
	void capabilitiesReachTheWebJson() {
		RolePreset preset = RolePreset.parse("lumberjack", RolePreset.readBundled("lumberjack"));
		var json = preset.toJson();
		assertEquals("lumberjack", json.get("id").getAsString());
		assertEquals("specialist", json.get("priceTier").getAsString());
		assertFalse(json.getAsJsonObject("capabilities").getAsJsonArray("can").isEmpty());
		assertEquals(12, json.getAsJsonObject("limits").get("maxSteps").getAsInt());
	}

	private static AgentTool stub(String name) {
		return ToolRegistry.tool(name, name, new com.google.gson.JsonObject(), (bot, args) -> null);
	}
}
