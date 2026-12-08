package gg.kai.aibrain.skill;

import java.util.List;
import java.util.Set;

/**
 * Read-only view of the server's recipes for the planner (TOK-2 step 4).
 * Item ids are strings so the planner stays unit-testable without Minecraft.
 */
public interface RecipeBook {
	/** One ingredient of a recipe: any of these items, this many times. */
	record IngredientReq(Set<String> anyOf, int count) {
	}

	/** One way to craft an item. */
	record RecipeOption(List<IngredientReq> inputs, int outputCount, boolean needsTable) {
	}

	/** All crafting options that produce {@code itemId}; empty when there is none. */
	List<RecipeOption> recipesFor(String itemId);
}
