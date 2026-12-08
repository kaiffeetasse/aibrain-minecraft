package gg.kai.aibrain.skill;

import it.unimi.dsi.fastutil.ints.IntList;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.server.MinecraftServer;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.crafting.CraftingRecipe;
import net.minecraft.world.item.crafting.Ingredient;
import net.minecraft.world.item.crafting.PlacementInfo;
import net.minecraft.world.item.crafting.RecipeHolder;
import net.minecraft.world.item.crafting.ShapedRecipe;
import net.minecraft.world.item.crafting.display.RecipeDisplay;
import net.minecraft.world.item.crafting.display.SlotDisplayContext;
import net.minecraft.util.context.ContextMap;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

/**
 * Builds the offline {@link RecipeBook} from the server's recipe manager once per
 * server start (TOK-2 step 4).
 *
 * <p>The result item comes from the recipe's own display, so no representative
 * crafting grid has to be invented; ingredients come from {@code placementInfo},
 * which counts each ingredient exactly as often as the recipe uses it.</p>
 */
public final class RecipeIndex implements RecipeBook {
	private final Map<String, List<RecipeOption>> crafting = new HashMap<>();
	private static volatile RecipeIndex instance;

	private RecipeIndex() {
	}

	public static RecipeIndex get(MinecraftServer server) {
		RecipeIndex local = instance;
		if (local == null) {
			synchronized (RecipeIndex.class) {
				local = instance;
				if (local == null) {
					local = build(server);
					instance = local;
				}
			}
		}
		return local;
	}

	public static void reset() {
		instance = null;
	}

	static RecipeIndex build(MinecraftServer server) {
		RecipeIndex index = new RecipeIndex();
		ContextMap context = SlotDisplayContext.fromLevel(server.overworld());
		int crafting = 0;
		int failed = 0;
		for (RecipeHolder<?> holder : server.getRecipeManager().getRecipes()) {
			if (!(holder.value() instanceof CraftingRecipe recipe)) {
				continue;
			}
			crafting++;
			try {
				List<RecipeDisplay> displays = recipe.display();
				if (displays.isEmpty()) {
					continue;
				}
				ItemStack result = displays.getFirst().result().resolveForFirstStack(context);
				if (result.isEmpty()) {
					continue;
				}
				PlacementInfo info = recipe.placementInfo();
				if (info.isImpossibleToPlace() || info.ingredients().isEmpty()) {
					continue;
				}
				List<IngredientReq> inputs = requirements(info);
				if (inputs.isEmpty()) {
					continue;
				}
				boolean table = needsTable(recipe, info);
				index.crafting.computeIfAbsent(id(result), key -> new ArrayList<>())
					.add(new RecipeOption(inputs, result.getCount(), table));
			} catch (RuntimeException exception) {
				// A broken or special recipe must not take the index down.
				failed++;
				if (failed <= 5) {
					gg.kai.aibrain.AIBrainMod.LOGGER.warn("RecipeIndex: skipped {} ({})",
						holder.id().identifier(), exception.toString());
				}
			}
		}
		gg.kai.aibrain.AIBrainMod.LOGGER.info(
			"RecipeIndex: {} items from {} crafting recipes ({} skipped)",
			index.crafting.size(), crafting, failed);
		for (String probe : List.of("minecraft:wooden_pickaxe", "minecraft:stone_pickaxe",
				"minecraft:iron_pickaxe", "minecraft:torch", "minecraft:crafting_table")) {
			gg.kai.aibrain.AIBrainMod.LOGGER.info("RecipeIndex probe {} -> {} options",
				probe, index.crafting.getOrDefault(probe, List.of()).size());
		}
		return index;
	}

	private static boolean needsTable(CraftingRecipe recipe, PlacementInfo info) {
		if (recipe instanceof ShapedRecipe shaped) {
			return shaped.getWidth() > 2 || shaped.getHeight() > 2;
		}
		return info.ingredients().size() > 4;
	}

	/** Counts how often each ingredient appears in the recipe's placement. */
	private static List<IngredientReq> requirements(PlacementInfo info) {
		IntList slots = info.slotsToIngredientIndex();
		int[] uses = new int[info.ingredients().size()];
		for (int i = 0; i < slots.size(); i++) {
			int index = slots.getInt(i);
			if (index >= 0 && index < uses.length) {
				uses[index]++;
			}
		}
		List<IngredientReq> result = new ArrayList<>();
		for (int i = 0; i < uses.length; i++) {
			if (uses[i] == 0) {
				continue;
			}
			Set<String> anyOf = new LinkedHashSet<>();
			Ingredient ingredient = info.ingredients().get(i);
			ingredient.items().forEach(holder -> anyOf.add(id(holder.value())));
			if (anyOf.isEmpty()) {
				continue;
			}
			result.add(new IngredientReq(Set.copyOf(anyOf), uses[i]));
		}
		return result;
	}

	private static String id(ItemStack stack) {
		return BuiltInRegistries.ITEM.getKey(stack.getItem()).toString();
	}

	private static String id(net.minecraft.world.item.Item item) {
		return BuiltInRegistries.ITEM.getKey(item).toString();
	}

	@Override
	public List<RecipeOption> recipesFor(String itemId) {
		return crafting.getOrDefault(itemId.contains(":") ? itemId : "minecraft:" + itemId, List.of());
	}

	public int size() {
		return crafting.size();
	}
}
