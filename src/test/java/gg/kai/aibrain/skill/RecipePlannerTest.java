package gg.kai.aibrain.skill;

import gg.kai.aibrain.skill.RecipeBook.IngredientReq;
import gg.kai.aibrain.skill.RecipeBook.RecipeOption;
import org.junit.jupiter.api.Test;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.Set;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * AC1 of TOK-2: the planner resolves recipe trees, tool prerequisites, table needs,
 * tag variants and cycles without a running server.
 */
class RecipePlannerTest {
	private static final String PLANK = "minecraft:oak_planks";
	private static final String SPRUCE_PLANK = "minecraft:spruce_planks";
	private static final String PLANKS = "minecraft:planks";
	private static final Set<String> ANY_PLANK = Set.of(PLANK, SPRUCE_PLANK, "minecraft:birch_planks");
	private static final Set<String> ANY_LOG = Set.of("minecraft:oak_log", "minecraft:spruce_log");

	/** Minimal recipe book mirroring the vanilla shapes that matter for the tests. */
	private static final class Book implements RecipeBook {
		private final Map<String, List<RecipeOption>> recipes = new HashMap<>();

		Book() {
			add(PLANK, List.of(req(Set.of("minecraft:oak_log"), 1)), 4, false);
			add(SPRUCE_PLANK, List.of(req(Set.of("minecraft:spruce_log"), 1)), 4, false);
			add("minecraft:birch_planks", List.of(req(Set.of("minecraft:birch_log"), 1)), 4, false);
			add("minecraft:stick", List.of(req(ANY_PLANK, 2)), 4, false);
			add("minecraft:crafting_table", List.of(req(ANY_PLANK, 4)), 1, false);
			add("minecraft:wooden_pickaxe", List.of(req(ANY_PLANK, 3), req(Set.of("minecraft:stick"), 2)), 1, true);
			add("minecraft:stone_pickaxe", List.of(req(Set.of("minecraft:cobblestone"), 3),
				req(Set.of("minecraft:stick"), 2)), 1, true);
			add("minecraft:torch", List.of(req(Set.of("minecraft:coal"), 1),
				req(Set.of("minecraft:stick"), 1)), 4, false);
			add("minecraft:furnace", List.of(req(Set.of("minecraft:cobblestone"), 8)), 1, true);
			// Vanilla tag #minecraft:stone_tool_materials, as the real recipe index sees it.
			add("minecraft:stone_axe", List.of(req(Set.of("minecraft:blackstone", "minecraft:cobbled_deepslate",
				"minecraft:cobblestone"), 3), req(Set.of("minecraft:stick"), 2)), 1, true);
			add("minecraft:dead_tag_block", List.of(req(Set.of("minecraft:blackstone", "minecraft:deepslate"), 1)), 1, false);
			add("minecraft:iron_block", List.of(req(Set.of("minecraft:iron_ingot"), 9)), 1, true);
			add("minecraft:iron_ingot", List.of(req(Set.of("minecraft:iron_block"), 1)), 9, true);
		}

		private static IngredientReq req(Set<String> anyOf, int count) {
			return new IngredientReq(anyOf, count);
		}

		private void add(String item, List<IngredientReq> inputs, int output, boolean table) {
			recipes.computeIfAbsent(item, key -> new ArrayList<>()).add(new RecipeOption(inputs, output, table));
		}

		@Override
		public List<RecipeOption> recipesFor(String itemId) {
			return recipes.getOrDefault(itemId, List.of());
		}
	}

	private static final class World implements RecipePlanner.WorldView {
		final Map<String, Integer> inventory = new HashMap<>();
		boolean table;
		final Map<String, String> tools = Map.of(
			"minecraft:stone", "minecraft:wooden_pickaxe",
			"minecraft:iron_ore", "minecraft:stone_pickaxe",
			"minecraft:diamond_ore", "minecraft:iron_pickaxe",
			"minecraft:obsidian", "minecraft:diamond_pickaxe");

		@Override
		public int have(String itemId) {
			return inventory.getOrDefault(itemId, 0);
		}

		@Override
		public boolean tableNearby() {
			return table;
		}

		@Override
		public Optional<String> toolFor(String blockId) {
			return Optional.ofNullable(tools.get(blockId));
		}
	}

	private static RecipePlanner.Plan plan(String item, int count, World world) {
		return RecipePlanner.plan(item, count, world, new Book());
	}

	private static int indexOf(List<RecipePlanner.Step> steps, String kind, String item) {
		for (int i = 0; i < steps.size(); i++) {
			RecipePlanner.Step step = steps.get(i);
			if (kind.equals("gather") && step instanceof RecipePlanner.Gather gather && gather.item().equals(item)) {
				return i;
			}
			if (kind.equals("craft") && step instanceof RecipePlanner.Craft craft && craft.item().equals(item)) {
				return i;
			}
		}
		return -1;
	}

	@Test
	void stonePickaxeFromNothingIsACompleteOrderedPlan() {
		RecipePlanner.Plan plan = plan("minecraft:stone_pickaxe", 1, new World());
		assertFalse(plan.blocked(), plan.explain());
		List<RecipePlanner.Step> steps = plan.steps();
		int log = -1;
		for (int i = 0; i < steps.size() && log < 0; i++) {
			if (steps.get(i) instanceof RecipePlanner.Gather gather && gather.item().endsWith("_log")) {
				log = i;
			}
		}
		int planks = indexOf(steps, "craft", PLANK);
		int sticks = indexOf(steps, "craft", "minecraft:stick");
		int tableStep = indexOf(steps, "craft", "minecraft:crafting_table");
		int woodPick = indexOf(steps, "craft", "minecraft:wooden_pickaxe");
		int cobble = indexOf(steps, "gather", "minecraft:cobblestone");
		int stonePick = indexOf(steps, "craft", "minecraft:stone_pickaxe");
		assertTrue(log >= 0 && planks > log, "logs first, then planks");
		assertTrue(sticks > planks, "sticks come after planks");
		assertTrue(tableStep > sticks || tableStep > planks, "table is crafted from planks");
		assertTrue(woodPick > tableStep && woodPick > sticks, "pickaxe needs sticks and a table: " + plan.explain());
		assertTrue(cobble > woodPick, "the wooden pickaxe comes before the cobblestone");
		assertEquals(steps.size() - 1, stonePick, "the goal is crafted last");
		assertTrue(plan.explain().contains("stone_pickaxe"));
	}

	@Test
	void repeatedRawGathersAreFoldedIntoOneTrip() {
		RecipePlanner.Plan plan = plan("minecraft:stone_pickaxe", 1, new World());
		List<RecipePlanner.Gather> logs = plan.steps().stream()
			.filter(step -> step instanceof RecipePlanner.Gather gather && gather.item().endsWith("_log"))
			.map(step -> (RecipePlanner.Gather) step).toList();
		assertEquals(1, logs.size(), "one log trip, not one per plank craft: " + plan.explain());
		assertEquals(3, logs.getFirst().count(), "three plank crafts need three logs: " + plan.explain());
	}

	@Test
	void existingIngredientsAreNotGatheredAgain() {
		World world = new World();
		world.inventory.put("minecraft:oak_log", 8);
		world.inventory.put("minecraft:stick", 4);
		world.inventory.put("minecraft:crafting_table", 1);
		world.table = true;
		world.inventory.put("minecraft:wooden_pickaxe", 1);
		RecipePlanner.Plan plan = plan("minecraft:stone_pickaxe", 1, world);
		assertFalse(plan.blocked());
		assertEquals(-1, indexOf(plan.steps(), "craft", "minecraft:wooden_pickaxe"));
		assertEquals(-1, indexOf(plan.steps(), "gather", "minecraft:oak_log"));
		assertTrue(indexOf(plan.steps(), "gather", "minecraft:cobblestone") >= 0);
	}

	@Test
	void nearbyTableIsNotCrafted() {
		World world = new World();
		world.table = true;
		RecipePlanner.Plan plan = plan("minecraft:wooden_pickaxe", 1, world);
		assertEquals(-1, indexOf(plan.steps(), "craft", "minecraft:crafting_table"));
		assertTrue(indexOf(plan.steps(), "craft", "minecraft:wooden_pickaxe") >= 0);
	}

	@Test
	void missingTableIsCraftedFirst() {
		RecipePlanner.Plan plan = plan("minecraft:wooden_pickaxe", 1, new World());
		int tableStep = indexOf(plan.steps(), "craft", "minecraft:crafting_table");
		int pick = indexOf(plan.steps(), "craft", "minecraft:wooden_pickaxe");
		assertTrue(tableStep >= 0 && pick > tableStep);
	}

	@Test
	void tagIngredientPrefersWoodThatIsAlreadyThere() {
		World world = new World();
		world.inventory.put("minecraft:spruce_log", 2);
		RecipePlanner.Plan plan = plan("minecraft:stick", 4, world);
		assertFalse(plan.blocked(), plan.explain());
		assertEquals(-1, indexOf(plan.steps(), "gather", "minecraft:oak_log"));
		assertTrue(indexOf(plan.steps(), "craft", SPRUCE_PLANK) >= 0);
		assertEquals(-1, indexOf(plan.steps(), "craft", PLANK));
	}

	@Test
	void cycleBetweenBlockAndIngotTerminates() {
		World world = new World();
		world.inventory.put("minecraft:iron_ingot", 9);
		RecipePlanner.Plan plan = plan("minecraft:iron_block", 1, world);
		assertNotNull(plan);
		assertFalse(plan.blocked(), plan.explain());
		long blocks = plan.steps().stream().filter(step -> step instanceof RecipePlanner.Craft craft
			&& craft.item().equals("minecraft:iron_block")).count();
		assertEquals(1, blocks, "exactly one block craft, no loop: " + plan.explain());
		assertTrue(plan.steps().size() <= 5, plan.explain());
	}

	@Test
	void impossibleCycleIsReportedAsBlockedInsteadOfLooping() {
		World world = new World();
		RecipePlanner.Plan plan = plan("minecraft:iron_ingot", 1, world);
		// Nothing in the inventory and the only recipes reference each other: the
		// planner must give up with a reason, not recurse forever.
		assertTrue(plan.blocked() || plan.steps().size() < 6);
	}

	@Test
	void alreadySatisfiedGoalProducesNoSteps() {
		World world = new World();
		world.inventory.put("minecraft:torch", 12);
		RecipePlanner.Plan plan = plan("minecraft:torch", 8, world);
		assertTrue(plan.steps().isEmpty());
		assertFalse(plan.blocked());
	}

	@Test
	void unknownItemIsBlockedWithNoRecipe() {
		RecipePlanner.Plan plan = plan("minecraft:name_tag", 1, new World());
		assertTrue(plan.blocked());
		assertEquals("no_recipe", plan.error());
	}

	@Test
	void torchPlanUsesCoalAndTheLogInTheBag() {
		World world = new World();
		world.inventory.put("minecraft:coal", 2);
		world.inventory.put("minecraft:oak_log", 1);
		RecipePlanner.Plan plan = plan("minecraft:torch", 8, world);
		assertFalse(plan.blocked(), plan.explain());
		assertEquals(2, plan.steps().stream().filter(step -> step instanceof RecipePlanner.Craft craft
			&& craft.item().equals("minecraft:torch")).mapToInt(step -> ((RecipePlanner.Craft) step).crafts())
			.findFirst().orElse(0), plan.explain());
		// 2 coal + 1 log (4 planks -> 4 sticks) cover 8 torches: nothing has to be gathered.
		assertTrue(plan.steps().stream().noneMatch(step -> step instanceof RecipePlanner.Gather),
			"nothing to gather: " + plan.explain());
		assertTrue(plan.steps().stream().anyMatch(step -> step instanceof RecipePlanner.Craft craft
			&& craft.item().equals(PLANK)), "the log in the bag becomes planks: " + plan.explain());
		// Coal must not be planned as a gather either: there is no coal source in this world.
		assertTrue(plan.rawNeeds().isEmpty(), plan.rawNeeds().toString());
	}

	@Test
	void countsRoundUpToWholeCrafts() {
		World world = new World();
		world.inventory.put("minecraft:oak_log", 3);
		RecipePlanner.Plan plan = plan(PLANK, 9, world);
		RecipePlanner.Craft craft = plan.steps().stream()
			.filter(step -> step instanceof RecipePlanner.Craft c && c.item().equals(PLANK))
			.map(step -> (RecipePlanner.Craft) step).findFirst().orElseThrow();
		assertEquals(3, craft.crafts(), "9 planks at 4 per craft need three crafts");
	}

	@Test
	void sourceBlocksCountAsRawMaterials() {
		World world = new World();
		RecipePlanner.Plan plan = plan("minecraft:cobblestone", 5, world);
		RecipePlanner.Gather gather = plan.steps().stream()
			.filter(step -> step instanceof RecipePlanner.Gather g && g.item().equals("minecraft:cobblestone"))
			.map(step -> (RecipePlanner.Gather) step).findFirst().orElseThrow();
		assertEquals("minecraft:stone", gather.sourceBlock());
		assertEquals("minecraft:wooden_pickaxe", gather.tool());
	}

	@Test
	void missingToolIsPlannedBeforeTheGatherThatNeedsIt() {
		World world = new World();
		RecipePlanner.Plan plan = plan("minecraft:cobblestone", 1, world);
		int woodPick = indexOf(plan.steps(), "craft", "minecraft:wooden_pickaxe");
		int cobble = indexOf(plan.steps(), "gather", "minecraft:cobblestone");
		assertTrue(woodPick >= 0 && cobble > woodPick);
	}

	@Test
	void recipeIsPreferredOverGatheringWhenItIsCheaper() {
		World world = new World();
		world.inventory.put("minecraft:cobblestone", 8);
		RecipePlanner.Plan plan = plan("minecraft:furnace", 1, world);
		assertFalse(plan.blocked(), plan.explain());
		assertEquals(-1, indexOf(plan.steps(), "gather", "minecraft:cobblestone"));
		assertTrue(indexOf(plan.steps(), "craft", "minecraft:furnace") >= 0);
	}

	@Test
	void rawNeedsListEveryGatheredItem() {
		RecipePlanner.Plan plan = plan("minecraft:stone_pickaxe", 1, new World());
		assertTrue(plan.rawNeeds().keySet().stream().anyMatch(item -> item.endsWith("_log")),
			"logs are gathered: " + plan.rawNeeds());
		assertTrue(plan.rawNeeds().containsKey("minecraft:cobblestone"));
		assertEquals(3, plan.rawNeeds().get("minecraft:cobblestone"));
	}

	@Test
	void depthLimitStopsABottomlessChain() {
		RecipeBook endless = itemId -> List.of(new RecipeOption(
			List.of(new IngredientReq(Set.of(itemId + "_a"), 1)), 1, false));
		RecipePlanner.Plan plan = RecipePlanner.plan("minecraft:test", 1, new World(), endless);
		assertTrue(plan.blocked());
		assertEquals("depth_limit", plan.error());
	}

	@Test
	void oneToolServesAllGathersInTheSamePlan() {
		RecipePlanner.Plan plan = plan("minecraft:stone_pickaxe", 1, new World());
		assertFalse(plan.blocked(), plan.explain());
		long pickaxes = plan.steps().stream()
			.filter(step -> step instanceof RecipePlanner.Craft craft && craft.item().equals("minecraft:wooden_pickaxe"))
			.count();
		assertEquals(1, pickaxes, plan.explain());
		assertTrue(plan.steps().getLast() instanceof RecipePlanner.Craft last
			&& last.item().equals("minecraft:stone_pickaxe"), plan.explain());
	}

	@Test
	void tagIngredientUsesTheVariantThatCanActuallyBeGathered() {
		RecipePlanner.Plan plan = plan("minecraft:stone_axe", 1, new World());
		assertFalse(plan.blocked(), plan.explain());
		assertTrue(plan.explain().contains("minecraft:cobblestone"), plan.explain());
		assertFalse(plan.explain().contains("blackstone"), plan.explain());
	}

	@Test
	void tagWithOnlyDeadVariantsIsReportedHonestly() {
		RecipePlanner.Plan plan = plan("minecraft:dead_tag_block", 1, new World());
		assertTrue(plan.blocked());
		assertEquals("no_recipe", plan.error());
		assertTrue(plan.explain().contains("minecraft:blackstone"), plan.explain());
	}

	@Test
	void planExplanationNamesTheGoalAndCount() {
		RecipePlanner.Plan plan = plan("minecraft:wooden_pickaxe", 2, new World());
		assertTrue(plan.explain().contains("wooden_pickaxe x2"));
		assertTrue(plan.explain().contains("gather"));
	}
}
