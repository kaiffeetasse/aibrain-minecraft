package gg.kai.aibrain.bot.tasks;

import com.google.gson.JsonArray;
import com.google.gson.JsonObject;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.resources.Identifier;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;

import java.util.List;
import java.util.function.Predicate;

import gg.kai.aibrain.AIBrainMod;
import gg.kai.aibrain.agent.tools.CoreTools;
import gg.kai.aibrain.bot.AIBrainPlayer;
import gg.kai.aibrain.bot.BotTask;
import gg.kai.aibrain.bot.CraftingHelper;
import gg.kai.aibrain.bot.InventoryTools;
import gg.kai.aibrain.skill.DropTable;
import gg.kai.aibrain.skill.HarvestRules;
import gg.kai.aibrain.skill.RecipeBook;
import gg.kai.aibrain.skill.RecipeIndex;
import gg.kai.aibrain.skill.RecipePlanner;
import gg.kai.aibrain.skill.SourceCatalog;

/**
 * Deterministic macro skill "get N of an item by any means" (TOK-2 step 4).
 *
 * <p>Plans the recipe tree once, then executes one step at a time and re-plans
 * after every step with the real inventory. That is the only way to stay honest
 * when drops differ from the plan (2 saplings instead of sticks) — and the plan
 * is capped at three re-plans without inventory progress, so it cannot loop.</p>
 */
public final class ObtainItemTask implements BotTask {
	private final Item item;
	private final String itemId;
	private final int count;

	private int haveBefore = -1;
	private int target;
	private int ticks;
	private int replans;
	private int lastHave = -1;
	private int staleReplans;
	private RecipePlanner.Plan plan;
	private List<RecipePlanner.Step> steps = List.of();
	private int index;
	private BotTask child;
	private int childSince;
	private boolean done;
	private boolean failed;
	private String stopped;
	private String error;
	private String result;

	public ObtainItemTask(Item item, int count) {
		this.item = item;
		this.itemId = BuiltInRegistries.ITEM.getKey(item).toString();
		this.count = Math.max(1, Math.min(256, count));
	}

	@Override
	public void tick(AIBrainPlayer bot) {
		if (done) {
			return;
		}
		ticks++;
		if (haveBefore < 0) {
			haveBefore = InventoryTools.count(bot, item);
			target = haveBefore + count;
			replan(bot);
			if (error != null) {
				return;
			}
		}
		if (InventoryTools.count(bot, item) >= target) {
			finish(true, null);
			return;
		}
		if (ticks > Math.max(20 * 900, count * 20 * 120)) {
			stop("timeout", "timeout after " + ticks + " ticks with "
				+ InventoryTools.count(bot, item) + "/" + target + " " + itemId);
			return;
		}

		if (child != null) {
			child.tick(bot);
			if (ticks - childSince > 20 * 300) {
				// A gather step legitimately takes 70–130 s (B1 median), so the old
				// 120 s limit killed working plans: B3 failed with "step
				// minecraft:wooden_pickaxe did not finish in 120 s" while gather_wood
				// was still felling a tree (measured 2026-12-08 10:23).
				String step = child.status();
				child.cancel(bot);
				child = null;
				stop("timeout", "step " + step + " did not finish in 300 s");
				return;
			}
			if (child.isDone()) {
				boolean childFailed = child.isFailed();
				String detail = child.status();
				child = null;
				if (InventoryTools.count(bot, item) >= target) {
					finish(true, null);
					return;
				}
				if (childFailed) {
					// One failed source is not the end: re-plan and try another route.
					noteProgress(bot);
					replan(bot);
					if (error != null) {
						return;
					}
					return;
				}
				noteProgress(bot);
				replan(bot);
			}
			return;
		}

		if (index >= steps.size()) {
			replan(bot);
			if (error != null) {
				return;
			}
			if (index >= steps.size()) {
				stop("no_progress", "plan produced no executable step for " + itemId);
				return;
			}
		}
		RecipePlanner.Step step = steps.get(index++);
		start(bot, step);
	}

	private void noteProgress(AIBrainPlayer bot) {
		int have = InventoryTools.count(bot, item);
		if (have <= lastHave) {
			staleReplans++;
		} else {
			staleReplans = 0;
		}
		lastHave = have;
	}

	private void replan(AIBrainPlayer bot) {
		replans++;
		int have = InventoryTools.count(bot, item);
		int missing = target - have;
		if (missing <= 0) {
			steps = List.of();
			index = 0;
			return;
		}
		RecipePlanner.WorldView view = new RecipePlanner.WorldView() {
			@Override
			public int have(String id) {
				Item resolved = resolve(id);
				return resolved == null ? 0 : InventoryTools.count(bot, resolved);
			}

			@Override
			public boolean tableNearby() {
				return CraftingHelper.tableNearby(bot, 4);
			}

			@Override
			public java.util.Optional<String> toolFor(String blockId) {
				return HarvestRules.minimumPickaxeForId(blockId);
			}
		};
		RecipeIndex index = RecipeIndex.get(bot.level().getServer());
		RecipePlanner.Plan fresh = RecipePlanner.plan(itemId, missing, view, index);
		if (plan == null) {
			plan = fresh;
		}
		steps = fresh.steps();
		this.index = 0;
		if (fresh.blocked()) {
			stop(fresh.error(), "cannot plan " + itemId + ": " + fresh.explain());
			return;
		}
		if (staleReplans > 3) {
			stop("no_progress", "3 re-plans without inventory progress for " + itemId);
		}
	}

	/** One planned step becomes a child task; crafting runs inline. */
	private void start(AIBrainPlayer bot, RecipePlanner.Step step) {
		if (step instanceof RecipePlanner.Gather gather) {
			if (SourceCatalog.isLog(gather.item())) {
				// The planner names one species as the cheapest tag variant (oak by
				// default). In a spruce forest that species is simply absent and the
				// whole plan died with no_source although trees stood right there.
				// Any log satisfies #minecraft:logs, so gather the family and let the
				// re-plan pick the matching planks variant.
				child = new GatherWoodTask(gather.count(), 48, null);
			} else if (SourceCatalog.blockFor(gather.item()).isPresent()) {
				String block = gather.sourceBlock();
				Predicate<net.minecraft.world.level.block.state.BlockState> filter = CoreTools.filterFor(block);
				if (filter == null) {
					stop("no_source", "unknown block " + block + " for " + gather.item());
					return;
				}
				String drop = DropTable.dropFor(block);
				child = new MineResourceTask(block, filter, drop, gather.count(), 56);
			} else if (gather.sourceMob() != null) {
				child = new AttackTask(gather.sourceMob(), false, Math.max(1, gather.count()));
			} else {
				stop("no_source", "no way to gather " + gather.item());
				return;
			}
			childSince = ticks;
			return;
		}
		if (step instanceof RecipePlanner.Craft craft) {
			// Craft the ingredient this step is about, not the plan's goal.
			// Measured 2026-12-08 09:23 (B6 torches): every step asked
			// CraftingHelper for the goal item, so "craft oak_planks" only ever
			// tried to craft a torch, failed without consuming anything and the
			// skill stopped after five ticks with no_progress.
			Item wanted = resolve(craft.item());
			if (wanted == null) {
				stop("no_recipe", "unknown craft step item " + craft.item());
				return;
			}
			JsonObject json = CraftingHelper.craft(bot, wanted, craft.crafts());
			if (!json.has("ok") || !json.get("ok").getAsBoolean()) {
				AIBrainMod.LOGGER.info("ObtainItemTask craft step {}{} failed: {}",
					craft.item(), " x" + craft.crafts(), json.get("error"));
			}
			noteProgress(bot);
			// The plan is a snapshot; every finished step has to be re-planned
			// against the real inventory (drops and whole output stacks differ).
			replan(bot);
			return;
		}
		stop("no_recipe", "unknown plan step " + step);
	}

	private static Item resolve(String id) {
		return BuiltInRegistries.ITEM.getOptional(
			Identifier.parse(id.contains(":") ? id : "minecraft:" + id)).orElse(null);
	}

	private void stop(String reason, String message) {
		stopped = reason;
		error = message;
		finish(false, message);
	}

	private void finish(boolean ok, String message) {
		if (done) {
			return;
		}
		done = true;
		failed = !ok;
		AIBrainPlayer bot = gg.kai.aibrain.bot.BotManager.getBot();
		int haveAfter = bot == null ? 0 : InventoryTools.count(bot, item);
		int gained = haveBefore < 0 ? 0 : haveAfter - haveBefore;
		JsonObject json = new JsonObject();
		json.addProperty("ok", ok && gained >= count);
		json.addProperty("skill", "obtain_item");
		json.addProperty("item", itemId);
		json.addProperty("wanted", count);
		json.addProperty("have_before", Math.max(0, haveBefore));
		json.addProperty("have_after", haveAfter);
		json.addProperty("gained", gained);
		json.addProperty("stopped", stopped);
		json.addProperty("error", message == null ? "" : message);
		json.addProperty("ticks", ticks);
		json.addProperty("replans", replans);
		json.addProperty("llm_calls", 0);
		if (plan != null) {
			JsonArray stepsJson = new JsonArray();
			for (RecipePlanner.Step step : plan.steps()) {
				JsonObject entry = new JsonObject();
				if (step instanceof RecipePlanner.Gather gather) {
					entry.addProperty("step", "gather");
					entry.addProperty("item", gather.item());
					entry.addProperty("count", gather.count());
				} else if (step instanceof RecipePlanner.Craft craft) {
					entry.addProperty("step", "craft");
					entry.addProperty("item", craft.item());
					entry.addProperty("crafts", craft.crafts());
				}
				stepsJson.add(entry);
			}
			json.add("plan", stepsJson);
			json.addProperty("explain", plan.explain());
		}
		result = json.toString();
		AIBrainMod.LOGGER.info("ObtainItemTask {}: gained {}/{} {}", ok ? "ok" : "failed", gained, count, itemId);
	}

	@Override
	public boolean isDone() {
		return done;
	}

	@Override
	public boolean isFailed() {
		return failed;
	}

	@Override
	public String status() {
		return "obtain_item[" + itemId + " " + (target == 0 ? count : target) + ", replans " + replans
			+ (error == null ? "" : ": " + error) + "]";
	}

	@Override
	public String resultJson() {
		return result;
	}

	@Override
	public void cancel(AIBrainPlayer bot) {
		if (child != null) {
			child.cancel(bot);
		}
		if (!done) {
			stop("cancelled", "cancelled by task manager");
		}
	}
}
