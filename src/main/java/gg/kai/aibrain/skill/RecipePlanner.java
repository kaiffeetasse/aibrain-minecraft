package gg.kai.aibrain.skill;

import gg.kai.aibrain.skill.RecipeBook.IngredientReq;
import gg.kai.aibrain.skill.RecipeBook.RecipeOption;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.Set;

/**
 * Backward resolution of "how do I get N of item X" (TOK-2 step 4).
 *
 * <p>Pure Java on purpose: no world, no registries, no ticking server. Input is a
 * {@link RecipeBook} plus a {@link WorldView}, output is an ordered list of steps
 * that a task executes. That makes the interesting part — costs, cycles, tool
 * prerequisites, tag ingredients — unit-testable (AC1).</p>
 */
public final class RecipePlanner {
	public static final int MAX_DEPTH = 8;
	/** Sentinel cost for an item that can neither be gathered nor crafted. */
	private static final long UNREACHABLE = Integer.MAX_VALUE / 4;

	public interface WorldView {
		int have(String itemId);

		boolean tableNearby();

		/** Cheapest tool needed to harvest the block, empty when bare hands suffice. */
		Optional<String> toolFor(String blockId);
	}

	public sealed interface Step permits Gather, Craft {
	}

	public record Gather(String item, int count, String sourceBlock, String sourceMob, String tool)
		implements Step {
	}

	public record Craft(String item, int crafts, int outputPerCraft, boolean needsTable, List<String> inputs)
		implements Step {
	}

	public record Plan(List<Step> steps, Map<String, Integer> rawNeeds, int depth, String explain, String error) {
		public boolean blocked() {
			return error != null;
		}
	}

	private RecipePlanner() {
	}

	public static Plan plan(String goalId, int count, WorldView world, RecipeBook book) {
		String goal = normalize(goalId);
		Planner planner = new Planner(world, book);
		planner.need(goal, Math.max(1, count), 0);
		return planner.build(goal, Math.max(1, count));
	}

	private static String normalize(String id) {
		return id.contains(":") ? id : "minecraft:" + id;
	}

	private static int ceilDiv(int a, int b) {
		return (a + b - 1) / b;
	}

	private static final class Planner {
		private final WorldView world;
		private final RecipeBook book;
		private final List<Step> steps = new ArrayList<>();
		/** Projected inventory: starts at the real amounts and is changed by every planned step. */
		private final Map<String, Integer> projected = new HashMap<>();
		private final Map<String, Integer> rawNeeds = new LinkedHashMap<>();
		private final Set<String> visiting = new HashSet<>();
		/** Tools are durable: one pickaxe serves every gather in the same plan. */
		private final Set<String> ensured = new HashSet<>();
		private String error;
		/** Which item could not be resolved; part of the explanation, not of the code. */
		private String errorItem;
		private int deepest;

		Planner(WorldView world, RecipeBook book) {
			this.world = world;
			this.book = book;
		}

		private int available(String item) {
			return projected.computeIfAbsent(item, world::have);
		}

		/** Consumes {@code amount} of {@code item} and plans whatever is missing. */
		void need(String item, int amount, int depth) {
			if (error != null || amount <= 0) {
				return;
			}
			deepest = Math.max(deepest, depth);
			if (depth > MAX_DEPTH) {
				error = "depth_limit";
				errorItem = item;
				return;
			}
			int available = available(item);
			int missing = amount - available;
			projected.put(item, available - amount);
			if (missing <= 0) {
				return;
			}
			if (visiting.contains(item)) {
				error = "depth_limit";
				errorItem = item;
				return;
			}

			Optional<String> blockSource = SourceCatalog.blockFor(item);
			Optional<String> mobSource = SourceCatalog.mobFor(item);
			boolean log = SourceCatalog.isLog(item);
			String tool = blockSource.map(source -> world.toolFor(source).orElse(null)).orElse(null);

			int rawCost = log || blockSource.isPresent() || mobSource.isPresent() ? missing : Integer.MAX_VALUE;
			RecipeOption best = null;
			int bestCost = Integer.MAX_VALUE;
			for (RecipeOption option : book.recipesFor(item)) {
				int cost = estimate(option, missing, depth + 1, new HashSet<>(Set.of(item)));
				if (cost < bestCost) {
					bestCost = cost;
					best = option;
				}
			}

			if (best != null && bestCost < rawCost) {
				craft(item, missing, best, depth);
				return;
			}
			if (rawCost != Integer.MAX_VALUE) {
				if (tool != null) {
					ensure(tool, 1, depth + 1);
					if (error != null) {
						return;
					}
				}
				rawNeeds.merge(item, missing, Integer::sum);
				projected.merge(item, missing, Integer::sum);
				steps.add(new Gather(item, missing, blockSource.orElse(null), mobSource.orElse(null), tool));
				return;
			}
			if (best != null) {
				craft(item, missing, best, depth);
				return;
			}
			error = "no_recipe";
			errorItem = item;
		}

		/**
		 * Plans {@code amount} of a durable prerequisite (a tool) at most once per plan.
		 * {@link #need} models consumption, which is right for ingredients but would ask
		 * for a second pickaxe before every further gather.
		 */
		private void ensure(String item, int amount, int depth) {
			if (error != null) {
				return;
			}
			if (ensured.contains(item) || available(item) >= amount) {
				ensured.add(item);
				return;
			}
			ensured.add(item);
			need(item, amount, depth);
		}

		private void craft(String item, int missing, RecipeOption option, int depth) {
			int output = Math.max(1, option.outputCount());
			int crafts = ceilDiv(missing, output);
			// Whole output stacks land in the inventory, so surplus planks/tables are
			// available to the next need instead of being gathered a second time.
			projected.merge(item, crafts * output, Integer::sum);
			if (option.needsTable() && !world.tableNearby() && available("minecraft:crafting_table") <= 0) {
				need("minecraft:crafting_table", 1, depth + 1);
				if (error != null) {
					return;
				}
				// A placed table is not consumed by crafting; undo need()'s bookkeeping
				// so the next 3x3 craft reuses it instead of crafting a second one.
				projected.merge("minecraft:crafting_table", 1, Integer::sum);
			}
			visiting.add(item);
			List<String> inputs = new ArrayList<>();
			for (IngredientReq ingredient : option.inputs()) {
				String variant = chooseVariant(ingredient.anyOf(), depth, new HashSet<>(visiting));
				inputs.add(variant + " x" + (ingredient.count() * crafts));
				need(variant, ingredient.count() * crafts, depth + 1);
				if (error != null) {
					visiting.remove(item);
					return;
				}
			}
			visiting.remove(item);
			steps.add(new Craft(item, crafts, output, option.needsTable(), inputs));
		}

		/**
		 * Picks the tag variant that is actually obtainable, cheapest first: what we hold
		 * beats what we can gather, which beats what we can craft, and only then do the
		 * vanilla defaults (oak wood, cobblestone) break ties.
		 *
		 * <p>This is what makes {@code #minecraft:stone_tool_materials} work: it lists
		 * blackstone and cobbled_deepslate next to cobblestone, and alphabetical order
		 * used to pick blackstone — an item with neither a source nor a recipe here.</p>
		 */
		private String chooseVariant(Set<String> anyOf, int depth, Set<String> seen) {
			List<String> ordered = new ArrayList<>(anyOf);
			ordered.sort(String::compareTo);
			String best = ordered.getFirst();
			long bestCost = Long.MAX_VALUE;
			int bestTie = Integer.MIN_VALUE;
			for (String candidate : ordered) {
				long cost = variantCost(candidate, depth + 1, seen);
				int tie = variantTieBreak(candidate);
				if (cost < bestCost || (cost == bestCost && tie > bestTie)) {
					bestCost = cost;
					bestTie = tie;
					best = candidate;
				}
			}
			return best;
		}

		/** Vanilla defaults, only used when two variants are equally reachable. */
		private static int variantTieBreak(String candidate) {
			if (candidate.startsWith("minecraft:oak_")) {
				return 30;
			}
			if (candidate.equals("minecraft:cobblestone")) {
				return 25;
			}
			if (candidate.equals("minecraft:cobbled_deepslate")) {
				return 5;
			}
			return 0;
		}

		/**
		 * Cost of one unit of {@code item}: 0 when held, 1 when it can be gathered,
		 * otherwise one plus the cheapest recipe behind it. Unreachable items cost
		 * {@link #UNREACHABLE}, so a dead tag member never wins against a live one.
		 */
		private long variantCost(String item, int depth, Set<String> seen) {
			if (available(item) > 0) {
				return 0;
			}
			if (SourceCatalog.hasSource(item)) {
				return 1;
			}
			if (depth > MAX_DEPTH || !seen.add(item)) {
				return UNREACHABLE;
			}
			long best = UNREACHABLE;
			for (RecipeOption option : book.recipesFor(item)) {
				long cost = estimate(option, 1, depth, new HashSet<>(seen));
				best = Math.min(best, cost);
			}
			seen.remove(item);
			return best >= UNREACHABLE ? UNREACHABLE : 1 + best;
		}

		/** Rough raw-material cost behind one recipe option; a heuristic, not an optimum. */
		private int estimate(RecipeOption option, int missing, int depth, Set<String> seen) {
			if (depth > MAX_DEPTH) {
				return Integer.MAX_VALUE / 4;
			}
			int crafts = ceilDiv(missing, Math.max(1, option.outputCount()));
			long total = 0;
			for (IngredientReq ingredient : option.inputs()) {
				String variant = chooseVariant(ingredient.anyOf(), depth, new HashSet<>(seen));
				int need = ingredient.count() * crafts;
				int missingVariant = need - available(variant);
				if (missingVariant <= 0) {
					continue;
				}
				if (SourceCatalog.hasSource(variant)) {
					total += missingVariant;
					continue;
				}
				if (!seen.add(variant)) {
					return Integer.MAX_VALUE / 4;
				}
				int best = Integer.MAX_VALUE;
				for (RecipeOption nested : book.recipesFor(variant)) {
					best = Math.min(best, estimate(nested, missingVariant, depth + 1, new HashSet<>(seen)));
				}
				if (best == Integer.MAX_VALUE) {
					return Integer.MAX_VALUE / 4;
				}
				total += best;
				if (total > 4096) {
					return 4096;
				}
			}
			return (int) Math.min(Integer.MAX_VALUE / 8, total);
		}

		Plan build(String goal, int count) {
			if (error != null) {
				String where = errorItem == null ? "" : " (at " + errorItem + ")";
				return new Plan(List.of(), Map.of(), deepest,
					"cannot plan " + count + " x " + goal + ": " + error + where, error);
			}
			List<Step> merged = mergeGathers(steps);
			return new Plan(List.copyOf(merged), new LinkedHashMap<>(rawNeeds), deepest,
				describe(goal, count, merged), null);
		}

		/**
		 * The depth-first resolution asks for the same raw material several times (one log
		 * per plank craft). Executing those as separate trips is wasteful, so equal gathers
		 * are folded into one at the position of the first occurrence — gathering earlier
		 * never breaks a later step.
		 */
		private static List<Step> mergeGathers(List<Step> steps) {
			List<Step> merged = new ArrayList<>(steps.size());
			Map<String, Integer> position = new HashMap<>();
			for (Step step : steps) {
				if (step instanceof Gather gather) {
					Integer existing = position.get(gather.item());
					if (existing != null) {
						Gather first = (Gather) merged.get(existing);
						merged.set(existing, new Gather(first.item(), first.count() + gather.count(),
							first.sourceBlock(), first.sourceMob(), first.tool()));
						continue;
					}
					position.put(gather.item(), merged.size());
				}
				merged.add(step);
			}
			return merged;
		}
	}

	private static String describe(String goal, int count, List<Step> steps) {
		StringBuilder text = new StringBuilder(goal).append(" x").append(count).append(": ");
		if (steps.isEmpty()) {
			return text.append("already have it").toString();
		}
		for (int i = 0; i < steps.size(); i++) {
			if (i > 0) {
				text.append(", ");
			}
			Step step = steps.get(i);
			if (step instanceof Gather gather) {
				text.append("gather ").append(gather.item()).append(" ").append(gather.count());
			} else if (step instanceof Craft craft) {
				text.append("craft ").append(craft.item()).append(" ").append(craft.crafts());
			}
		}
		return text.toString();
	}
}
