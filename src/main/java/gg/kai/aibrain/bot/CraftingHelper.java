package gg.kai.aibrain.bot;

import com.google.gson.JsonArray;
import com.google.gson.JsonObject;
import it.unimi.dsi.fastutil.ints.IntList;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.crafting.CraftingInput;
import net.minecraft.world.item.crafting.CraftingRecipe;
import net.minecraft.world.item.crafting.Ingredient;
import net.minecraft.world.item.crafting.PlacementInfo;
import net.minecraft.world.item.crafting.RecipeHolder;

import java.util.ArrayList;
import java.util.List;

/**
 * Crafts through the real recipe manager: the same recipe, the same
 * ingredients and the same result the game would produce, without simulating a
 * GUI. Placement is verified with {@link CraftingRecipe#matches}, so a wrong
 * shape cannot silently produce items.
 */
public final class CraftingHelper {
	private static final int[][] GRIDS = {{3, 3}, {2, 2}, {2, 3}, {3, 2}, {1, 3}, {3, 1}, {1, 2}, {2, 1}, {1, 1}};

	private CraftingHelper() {
	}

	private record Plan(CraftingRecipe recipe, int width, int height, int[] slotIngredient, int craftable) {
	}

	public static JsonObject craft(AIBrainPlayer bot, Item item, int count) {
		ServerLevel level = bot.level();
		Plan plan = findPlan(bot, item);
		if (plan == null) {
			String hint = requiresTable(bot, item) ? " (this recipe needs a crafting table within 4 blocks)" : "";
			return error("nothing craftable into " + id(item) + " with the current inventory" + hint);
		}
		int done = 0;
		String stop = "";
		for (int i = 0; i < count; i++) {
			// Check room BEFORE consuming anything. Crafting into a full main
			// inventory used to consume the ingredients and throw the result on
			// the ground (Inventory.add returned false), while the tool still
			// answered ok:true — measured 2026-12-07 01:02 (36/36 slots, 44
			// planks gone, no item in the inventory; the agent concluded
			// "crafting is broken").
			ItemStack preview = preview(bot, plan);
			if (preview.isEmpty()) {
				stop = i == 0 ? "ingredients missing" : "ran out of ingredients after " + done;
				break;
			}
			if (!canHold(bot, preview)) {
				stop = String.format(
					"main inventory full (%d/%d slots): drop something first — nothing was crafted",
					BotActions.usedSlots(bot), BotActions.mainSlotCount(bot));
				break;
			}
			ItemStack result = execute(bot, plan);
			if (result.isEmpty()) {
				stop = i == 0 ? "ingredients missing" : "ran out of ingredients after " + done;
				break;
			}
			if (!bot.getInventory().add(result)) {
				// Unreachable after canHold; never hide it if it happens anyway.
				bot.spawnAtLocation(bot.level(), result);
				stop = "crafted " + id(item) + " but the main inventory could not take it; result dropped at your feet";
				break;
			}
			done++;
		}
		JsonObject json = new JsonObject();
		json.addProperty("ok", done > 0);
		json.addProperty("crafted", done);
		json.addProperty("requested", count);
		json.addProperty("item", id(item));
		json.addProperty("free_slots", BotActions.mainSlotCount(bot) - BotActions.usedSlots(bot));
		if (done == 0) {
			json.addProperty("error", stop.isBlank() ? "crafting failed" : stop);
		} else if (!stop.isBlank()) {
			json.addProperty("note", stop);
		}
		return json;
	}

	private static Plan findPlan(AIBrainPlayer bot, Item wanted) {
		ServerLevel level = bot.level();
		for (RecipeHolder<?> holder : level.getServer().getRecipeManager().getRecipes()) {
			if (!(holder.value() instanceof CraftingRecipe recipe)) {
				continue;
			}
			PlacementInfo info = recipe.placementInfo();
			if (info.isImpossibleToPlace()) {
				continue;
			}
			IntList slots = info.slotsToIngredientIndex();
			List<Ingredient> ingredients = info.ingredients();
			int slotsCount = slots.size();
			if (slotsCount > 4 && !tableNearby(bot, 4)) {
				continue;
			}
			for (int[] grid : GRIDS) {
				int width = grid[0];
				int height = grid[1];
				if (width * height < slotsCount) {
					continue;
				}
				int[] mapping = mapSlots(slots, slotsCount, width, height);
				if (mapping == null) {
					continue;
				}
				int craftable = maxCrafts(bot, ingredients, mapping);
				if (craftable <= 0) {
					continue;
				}
				CraftingInput input = buildInput(bot, ingredients, mapping, width, height);
				if (input == null || !recipe.matches(input, level)) {
					continue;
				}
				ItemStack result = recipe.assemble(input);
				if (result.isEmpty() || !result.is(wanted)) {
					continue;
				}
				return new Plan(recipe, width, height, mapping, craftable);
			}
		}
		return null;
	}

	/** Maps recipe slot indexes onto a wider grid while preserving rows. */
	private static int[] mapSlots(IntList slots, int slotsCount, int width, int height) {
		int[] mapping = new int[width * height];
		java.util.Arrays.fill(mapping, -1);
		// Try to find the recipe's own width so rows stay rows.
		for (int recipeWidth = 1; recipeWidth <= 3; recipeWidth++) {
			if (slotsCount % recipeWidth != 0) {
				continue;
			}
			int recipeHeight = slotsCount / recipeWidth;
			if (recipeHeight > 3 || recipeWidth > width || recipeHeight > height) {
				continue;
			}
			for (int i = 0; i < slotsCount; i++) {
				int row = i / recipeWidth;
				int col = i % recipeWidth;
				mapping[row * width + col] = slots.getInt(i);
			}
			return mapping;
		}
		return null;
	}

	private static int maxCrafts(AIBrainPlayer bot, List<Ingredient> ingredients, int[] mapping) {
		int[] needed = new int[ingredients.size()];
		for (int ingredientIndex : mapping) {
			if (ingredientIndex >= 0) {
				needed[ingredientIndex]++;
			}
		}
		int max = Integer.MAX_VALUE;
		for (int i = 0; i < ingredients.size(); i++) {
			if (needed[i] == 0) {
				continue;
			}
			int available = 0;
			for (int slot = 0; slot < bot.getInventory().getContainerSize(); slot++) {
				ItemStack stack = bot.getInventory().getItem(slot);
				if (!stack.isEmpty() && ingredients.get(i).test(stack)) {
					available += stack.getCount();
				}
			}
			max = Math.min(max, available / needed[i]);
		}
		return max == Integer.MAX_VALUE ? 0 : max;
	}

	private static CraftingInput buildInput(AIBrainPlayer bot, List<Ingredient> ingredients, int[] mapping,
			int width, int height) {
		List<ItemStack> grid = new ArrayList<>();
		for (int i = 0; i < width * height; i++) {
			grid.add(ItemStack.EMPTY);
		}
		for (int slot = 0; slot < mapping.length && slot < grid.size(); slot++) {
			int ingredientIndex = mapping[slot];
			if (ingredientIndex < 0) {
				continue;
			}
			Ingredient ingredient = ingredients.get(ingredientIndex);
			ItemStack found = takeOne(bot, ingredient);
			if (found.isEmpty()) {
				return null;
			}
			grid.set(slot, found);
		}
		return CraftingInput.of(width, height, grid);
	}

	private static ItemStack takeOne(AIBrainPlayer bot, Ingredient ingredient) {
		for (int slot = 0; slot < bot.getInventory().getContainerSize(); slot++) {
			ItemStack stack = bot.getInventory().getItem(slot);
			if (!stack.isEmpty() && ingredient.test(stack)) {
				ItemStack copy = stack.copy();
				copy.setCount(1);
				return copy;
			}
		}
		return ItemStack.EMPTY;
	}

	private static ItemStack preview(AIBrainPlayer bot, Plan plan) {
		CraftingInput input = buildInput(bot, plan.recipe().placementInfo().ingredients(), plan.slotIngredient(),
			plan.width(), plan.height());
		if (input == null || !plan.recipe().matches(input, bot.level())) {
			return ItemStack.EMPTY;
		}
		return plan.recipe().assemble(input);
	}

	/** True when the main inventory can take the whole result stack without dropping it. */
	private static boolean canHold(AIBrainPlayer bot, ItemStack result) {
		for (int slot = 0; slot < BotActions.mainSlotCount(bot); slot++) {
			ItemStack stack = bot.getInventory().getItem(slot);
			if (stack.isEmpty()) {
				return true;
			}
			if (ItemStack.isSameItemSameComponents(stack, result)
				&& stack.getCount() + result.getCount() <= stack.getMaxStackSize()) {
				return true;
			}
		}
		return false;
	}

	private static ItemStack execute(AIBrainPlayer bot, Plan plan) {
		ServerLevel level = bot.level();
		CraftingInput input = buildInput(bot, plan.recipe().placementInfo().ingredients(), plan.slotIngredient(),
			plan.width(), plan.height());
		if (input == null || !plan.recipe().matches(input, level)) {
			return ItemStack.EMPTY;
		}
		ItemStack result = plan.recipe().assemble(input);
		if (result.isEmpty()) {
			return ItemStack.EMPTY;
		}
		// Consume exactly one item per filled slot.
		for (int ingredientIndex : plan.slotIngredient()) {
			if (ingredientIndex < 0) {
				continue;
			}
			Ingredient ingredient = plan.recipe().placementInfo().ingredients().get(ingredientIndex);
			for (int slot = 0; slot < bot.getInventory().getContainerSize(); slot++) {
				ItemStack stack = bot.getInventory().getItem(slot);
				if (!stack.isEmpty() && ingredient.test(stack)) {
					stack.shrink(1);
					if (stack.isEmpty()) {
						bot.getInventory().setItem(slot, ItemStack.EMPTY);
					}
					break;
				}
			}
		}
		bot.getInventory().setChanged();
		return result;
	}

	private static JsonObject error(String message) {
		JsonObject json = new JsonObject();
		json.addProperty("ok", false);
		json.addProperty("error", message);
		return json;
	}

	/** True when a crafting table is within crafting reach (3x3 recipes need one). */
	public static boolean tableNearby(AIBrainPlayer bot, int radius) {
		net.minecraft.core.BlockPos center = bot.blockPosition();
		for (net.minecraft.core.BlockPos pos : net.minecraft.core.BlockPos.betweenClosed(
			center.offset(-radius, -2, -radius), center.offset(radius, 2, radius))) {
			if (bot.level().getBlockState(pos).is(net.minecraft.world.level.block.Blocks.CRAFTING_TABLE)) {
				return true;
			}
		}
		return false;
	}

	public static String id(Item item) {
		return BuiltInRegistries.ITEM.getKey(item).toString();
	}

	/** True when a recipe for this item exists but only with a 3x3 grid. */
	private static boolean requiresTable(AIBrainPlayer bot, Item wanted) {
		ServerLevel level = bot.level();
		for (RecipeHolder<?> holder : level.getServer().getRecipeManager().getRecipes()) {
			if (holder.value() instanceof CraftingRecipe recipe
				&& recipe.placementInfo().slotsToIngredientIndex().size() > 4) {
				for (int[] grid : GRIDS) {
					if (grid[0] * grid[1] < recipe.placementInfo().slotsToIngredientIndex().size()) {
						continue;
					}
					int[] mapping = mapSlots(recipe.placementInfo().slotsToIngredientIndex(),
						recipe.placementInfo().slotsToIngredientIndex().size(), grid[0], grid[1]);
					if (mapping == null || maxCrafts(bot, recipe.placementInfo().ingredients(), mapping) <= 0) {
						continue;
					}
					CraftingInput input = buildInput(bot, recipe.placementInfo().ingredients(), mapping, grid[0], grid[1]);
					if (input != null && recipe.matches(input, level) && recipe.assemble(input).is(wanted)) {
						return true;
					}
				}
			}
		}
		return false;
	}

	public static JsonArray ids(List<ItemStack> stacks) {
		JsonArray array = new JsonArray();
		for (ItemStack stack : stacks) {
			array.add(id(stack.getItem()));
		}
		return array;
	}
}
