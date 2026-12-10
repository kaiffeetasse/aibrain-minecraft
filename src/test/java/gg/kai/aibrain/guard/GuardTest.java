package gg.kai.aibrain.guard;

import org.junit.jupiter.api.Test;

import java.util.List;
import java.util.Set;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

/** QA-2: the full matrix — 4 modes × blacklist/whitelist/protected/region/per-bot. */
class GuardTest {

	private static final String LAVA = "minecraft:lava";
	private static final String TNT = "minecraft:tnt";
	private static final String STONE = "minecraft:stone";

	private static GuardRules.Decision decide(GuardConfig config, String bot, String world,
			GuardRules.Action action, String id) {
		return GuardRules.evaluate(config, bot, world, action, List.of(GuardRules.Target.of(id)));
	}

	@Test
	void defaultConfigBlocksLavaAndProtectsChests() {
		GuardConfig config = GuardConfig.defaults();
		assertEquals(GuardConfig.BLOCK, config.mode());
		assertTrue(decide(config, "AIBrain", "minecraft:overworld", GuardRules.Action.PLACE, LAVA).denied());
		assertTrue(decide(config, "AIBrain", "minecraft:overworld", GuardRules.Action.BREAK, TNT).denied());
		assertFalse(decide(config, "AIBrain", "minecraft:overworld", GuardRules.Action.BREAK, STONE).denied());
		// breaking someone's chest is denied, placing your own is fine
		assertTrue(decide(config, "AIBrain", "minecraft:overworld", GuardRules.Action.BREAK, "minecraft:chest").denied());
		assertFalse(decide(config, "AIBrain", "minecraft:overworld", GuardRules.Action.PLACE, "minecraft:chest").denied());
		// wildcard patterns
		assertTrue(GuardConfig.matches(Set.of("minecraft:*_shulker_box"), "minecraft:red_shulker_box"));
		assertFalse(GuardConfig.matches(Set.of("minecraft:*_shulker_box"), "minecraft:chest"));
	}

	@Test
	void craftingAFurnaceIsNotBreakingSomeoneElsesFurnace() {
		GuardConfig config = GuardConfig.defaults(); // furnace is in protected_blocks
		assertTrue(decide(config, "AIBrain", "minecraft:overworld", GuardRules.Action.BREAK,
				"minecraft:furnace").denied(), "breaking someone's furnace stays denied");
		assertFalse(decide(config, "AIBrain", "minecraft:overworld", GuardRules.Action.CRAFT,
				"minecraft:furnace").denied(), "crafting touches no world block");
		// The blacklist still applies to crafting: tnt is never produced.
		assertTrue(decide(config, "AIBrain", "minecraft:overworld", GuardRules.Action.CRAFT, TNT).denied());
	}

	@Test
	void toolMappingSeparatesCraftingAndReadingFromBreaking() {
		assertEquals(GuardRules.Action.CRAFT, Guard.actionFor("craft"));
		assertEquals(GuardRules.Action.BREAK, Guard.actionFor("mine_block"));
		assertEquals(GuardRules.Action.USE, Guard.actionFor("use_block"));
		for (String readOnly : List.of("scan_blocks", "get_state", "inventory", "guide_search")) {
			assertTrue(Guard.readsOnly(readOnly), readOnly + " must never be guarded as a block action");
		}
		for (String mutating : List.of("mine_block", "place_block", "use_block", "craft", "gather_wood")) {
			assertFalse(Guard.readsOnly(mutating), mutating + " changes the world or the inventory");
		}
	}

	@Test
	void ownPlacedBlocksAreNotForeignBuilds() {
		Guard.clearOwnPlaces();
		assertFalse(Guard.isOwnPlace("minecraft:overworld", 571, 110, 603));
		Guard.noteOwnPlaceAt("minecraft:overworld", 571, 110, 603);
		assertTrue(Guard.isOwnPlace("minecraft:overworld", 571, 110, 603));
		// keyed by world and exact position, never a wildcard
		assertFalse(Guard.isOwnPlace("minecraft:the_nether", 571, 110, 603));
		assertFalse(Guard.isOwnPlace("minecraft:overworld", 571, 110, 604));
		Guard.clearOwnPlaces();
	}

	@Test
	void offAllowsWarnLogsBlockDeniesDryRunDenies() {
		assertFalse(decide(parse("{\"mode\":\"off\"}"), "AIBrain", "w", GuardRules.Action.PLACE, LAVA).denied());
		GuardRules.Decision warn = decide(parse("{\"mode\":\"warn\"}"), "AIBrain", "w", GuardRules.Action.PLACE, LAVA);
		assertFalse(warn.denied(), "warn must let the action through");
		assertEquals("warn", warn.verdict());
		assertEquals("blacklist:" + LAVA, warn.rule());
		assertTrue(decide(parse("{\"mode\":\"block\"}"), "AIBrain", "w", GuardRules.Action.PLACE, LAVA).denied());
		assertTrue(decide(parse("{\"mode\":\"dry-run\"}"), "AIBrain", "w", GuardRules.Action.PLACE, LAVA).denied());
	}

	@Test
	void whitelistLiftsOnlyTheNamedTarget() {
		GuardConfig config = parse("{\"mode\":\"block\",\"whitelist\":[\"tnt\"]}");
		assertFalse(decide(config, "AIBrain", "w", GuardRules.Action.PLACE, TNT).denied());
		assertTrue(decide(config, "AIBrain", "w", GuardRules.Action.PLACE, LAVA).denied());
	}

	@Test
	void perWorldModeOverrides() {
		GuardConfig config = parse("{\"mode\":\"block\",\"per_world\":{\"minecraft:the_nether\":{\"mode\":\"off\"}}}");
		assertTrue(decide(config, "AIBrain", "minecraft:overworld", GuardRules.Action.PLACE, LAVA).denied());
		assertFalse(decide(config, "AIBrain", "minecraft:the_nether", GuardRules.Action.PLACE, LAVA).denied());
	}

	@Test
	void perBotWhitelistOnlyForThatBot() {
		GuardConfig config = parse("{\"mode\":\"block\",\"per_bot\":{\"Tester\":{\"whitelist\":[\"tnt\"]}}}");
		assertFalse(decide(config, "Tester", "w", GuardRules.Action.PLACE, TNT).denied());
		assertTrue(decide(config, "AIBrain", "w", GuardRules.Action.PLACE, TNT).denied());
		assertTrue(decide(config, "Tester", "w", GuardRules.Action.PLACE, LAVA).denied());
	}

	@Test
	void protectedRegionsBlockEverythingInside() {
		GuardConfig config = parse("""
				{"mode":"block","regions":[{"name":"base","world":"minecraft:overworld",
				 "from":[10,60,10],"to":[20,70,20]}]}
				""");
		var inside = new GuardRules.Target(STONE, 15, 64, 15);
		var outside = new GuardRules.Target(STONE, 40, 64, 40);
		assertTrue(GuardRules.evaluate(config, "AIBrain", "minecraft:overworld", GuardRules.Action.BREAK,
				List.of(inside)).denied());
		assertFalse(GuardRules.evaluate(config, "AIBrain", "minecraft:overworld", GuardRules.Action.BREAK,
				List.of(outside)).denied());
		assertEquals("region:base", GuardRules.evaluate(config, "AIBrain", "minecraft:overworld",
				GuardRules.Action.BREAK, List.of(inside)).rule());
	}

	@Test
	void panicDeniesEverythingAndIsReportedFirst() {
		GuardConfig config = parse("{\"mode\":\"off\",\"panic\":true}");
		GuardRules.Decision decision = decide(config, "AIBrain", "w", GuardRules.Action.BREAK, STONE);
		assertTrue(decision.denied());
		assertEquals("panic", decision.rule());
	}

	@Test
	void badModeAndBadJsonAreRejectedReadably() {
		IllegalArgumentException mode = assertThrows(IllegalArgumentException.class,
				() -> parse("{\"mode\":\"friendly\"}"));
		assertTrue(mode.getMessage().contains("unknown guard mode"));
		assertThrows(IllegalArgumentException.class, () -> parse("{oops"));
	}

	@Test
	void configRoundTripKeepsEveryLayer() {
		String json = """
				{"mode":"warn","blacklist":["tnt"],"whitelist":["chest"],"protected_blocks":["furnace"],
				 "regions":[{"name":"a","world":"minecraft:overworld","from":[0,0,0],"to":[1,1,1]}],
				 "per_world":{"minecraft:the_end":{"mode":"off"}},
				 "per_bot":{"Tester":{"mode":"block","whitelist":["tnt"]}},"panic":false}
				""";
		GuardConfig config = GuardConfig.parse(json);
		GuardConfig again = GuardConfig.parse(config.toJson().toString());
		// int[] has identity equality, so compare field by field.
		assertEquals(config.mode(), again.mode());
		assertEquals(config.blacklist(), again.blacklist());
		assertEquals(config.whitelist(), again.whitelist());
		assertEquals(config.protectedBlocks(), again.protectedBlocks());
		assertEquals(config.regions().size(), again.regions().size());
		assertEquals(config.regions().getFirst().name(), again.regions().getFirst().name());
		assertEquals(config.regions().getFirst().from()[0], again.regions().getFirst().from()[0]);
		assertEquals(config.perWorld(), again.perWorld());
		assertEquals(config.perBot(), again.perBot());
		assertEquals(config.panic(), again.panic());
		assertEquals("off", again.modeFor("AIBrain", "minecraft:the_end"));
		assertEquals("block", again.modeFor("Tester", "minecraft:the_end"));
	}

	private static GuardConfig parse(String json) {
		return GuardConfig.parse(json);
	}
}
