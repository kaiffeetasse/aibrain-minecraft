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

	/** Every tool name this build registers (CoreTools + SkillTools + tools). */
	private static final java.util.Set<String> KNOWN_TOOLS = java.util.Set.of(
		"get_state", "scan_blocks", "wait", "inventory", "move_to", "mine_block",
		"mine_nearest", "place_block", "chat", "craft", "container", "attack",
		"use_block", "eat", "equip", "drop", "build_box", "ensure_item",
		"interact_entity", "collect_items", "find_entities", "enter_portal", "shoot",
		"fish", "finish", "gather_wood", "mine_resource", "obtain_item", "follow_player",
		"guide_read", "guide_search", "recall", "remember", "save_skill", "list_skills",
		"recall_skills", "web_search", "fetch_url", "github_file", "list_mods",
		"locate_biome");

	private static final java.util.List<String> ALL_ROLES = java.util.List.of(
		"lumberjack", "miner", "prospector", "builder",
		"alchemist", "farmer", "guard", "angler");

	@Test
	void allEightBundledPresetsAreReadableAndDistinct() {
		assertEquals(8, ALL_ROLES.size());
		java.util.Set<String> names = new java.util.HashSet<>();
		for (String id : ALL_ROLES) {
			String json = RolePreset.readBundled(id);
			assertNotNull(json, "missing bundled preset " + id);
			RolePreset preset = RolePreset.parse(id, json);
			assertEquals(id, preset.id());
			assertFalse(preset.displayName().isBlank());
			assertFalse(preset.prompt().isBlank());
			assertTrue(preset.can().size() >= 3, id + " needs a real capability mask");
			assertFalse(preset.cannot().isEmpty(), id + " must say what it cannot do");
			assertTrue(preset.tools().contains("finish"), id + " must always be able to finish");
			assertTrue(preset.tools().size() < 30, id + ": a role must stay smaller than the all-rounder");
			assertEquals(preset.tools().size(), new java.util.HashSet<>(preset.tools()).size(),
				id + " lists a tool twice");
			assertTrue(names.add(preset.displayName()), "duplicate display name " + preset.displayName());
			for (String tool : preset.tools()) {
				assertTrue(KNOWN_TOOLS.contains(tool), id + " names unknown tool " + tool);
			}
		}
	}

	@Test
	void eachProfessionOwnsItsSignatureToolAndNotItsNeighbours() {
		java.util.Map<String, String> signature = new java.util.LinkedHashMap<>();
		signature.put("lumberjack", "gather_wood");
		signature.put("miner", "mine_resource");
		signature.put("prospector", "mine_resource");
		signature.put("builder", "build_box");
		signature.put("alchemist", "use_block");
		signature.put("farmer", "place_block");
		signature.put("guard", "attack");
		signature.put("angler", "fish");
		for (var entry : signature.entrySet()) {
			RolePreset preset = RolePreset.parse(entry.getKey(),
				RolePreset.readBundled(entry.getKey()));
			assertTrue(preset.tools().contains(entry.getValue()),
				entry.getKey() + " must be able to " + entry.getValue());
		}

		RolePreset guard = RolePreset.parse("guard", RolePreset.readBundled("guard"));
		assertFalse(guard.tools().contains("place_block"));
		assertFalse(guard.tools().contains("build_box"));
		assertTrue(guard.tools().contains("shoot"));

		RolePreset angler = RolePreset.parse("angler", RolePreset.readBundled("angler"));
		assertFalse(angler.tools().contains("attack"));
		assertFalse(angler.tools().contains("mine_block"));

		RolePreset farmer = RolePreset.parse("farmer", RolePreset.readBundled("farmer"));
		assertFalse(farmer.tools().contains("attack"));
		assertFalse(farmer.tools().contains("mine_resource"));

		RolePreset alchemist = RolePreset.parse("alchemist", RolePreset.readBundled("alchemist"));
		assertFalse(alchemist.tools().contains("mine_block"));
		assertTrue(alchemist.tools().contains("container"));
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
