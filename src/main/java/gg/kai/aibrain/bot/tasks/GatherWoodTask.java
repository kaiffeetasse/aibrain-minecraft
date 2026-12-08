package gg.kai.aibrain.bot.tasks;

import com.google.gson.JsonObject;
import net.minecraft.core.BlockPos;
import net.minecraft.tags.BlockTags;
import net.minecraft.tags.ItemTags;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.block.state.BlockState;

import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Deque;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import java.util.function.Predicate;

import gg.kai.aibrain.AIBrainMod;
import gg.kai.aibrain.bot.AIBrainPlayer;
import gg.kai.aibrain.bot.BotTask;
import gg.kai.aibrain.bot.Navigator;
import gg.kai.aibrain.skill.TreeFeller;
import gg.kai.aibrain.util.BlockScan;

/**
 * Deterministic macro skill "get N more logs" (TOK-2 step 2).
 *
 * <p>No LLM in the execution: find a natural tree (persistent=false leaves), fell
 * every log bottom-up, collect the drops, repeat until the inventory holds
 * {@code have_before + count} logs. The goal is absolute, so an interruption can
 * re-plan instead of restarting.</p>
 *
 * <p>Honest reporting: logs the bot cannot reach stay standing and are counted in
 * {@code floating_logs_left}; {@code gained} is always the inventory difference.</p>
 */
public final class GatherWoodTask implements BotTask {
	private static final int[] RADII = {32, 64, 96};
	private static final int CANDIDATES = 5;

	private final int count;
	private final int startRadius;
	private final Predicate<ItemStack> itemFilter;
	private final Set<BlockPos> tried = new HashSet<>();

	private int haveBefore = -1;
	private int target;
	private int ticks;
	private int radiusIndex;
	private int treesFelled;
	private int mined;
	private int floating;
	private int failedBreaks;
	private List<BlockPos> currentLogs = List.of();
	private BlockPos currentTree;
	private boolean sweepPending;
	private Deque<BlockPos> queue = new ArrayDeque<>();
	private BotTask child;
	private int childSince;
	private boolean done;
	private boolean failed;
	private String stopped;
	private String error;
	private String result;

	public GatherWoodTask(int count, int radius, String logType) {
		this.count = Math.max(1, Math.min(256, count));
		int wanted = Math.max(8, Math.min(96, radius));
		this.startRadius = wanted;
		final net.minecraft.world.item.Item exact = logType == null || logType.isBlank()
			? null : resolveItem(logType);
		this.itemFilter = exact == null ? stack -> stack.is(ItemTags.LOGS) : stack -> stack.is(exact);
	}

	private static net.minecraft.world.item.Item resolveItem(String id) {
		String full = id.contains(":") ? id : "minecraft:" + id;
		return net.minecraft.core.registries.BuiltInRegistries.ITEM
			.getOptional(net.minecraft.resources.Identifier.parse(full)).orElse(null);
	}

	@Override
	public void tick(AIBrainPlayer bot) {
		if (done) {
			return;
		}
		ticks++;
		if (haveBefore < 0) {
			haveBefore = countLogs(bot);
			target = haveBefore + count;
			radiusIndex = 0;
			while (radiusIndex < RADII.length - 1 && RADII[radiusIndex] < startRadius) {
				radiusIndex++;
			}
		}
		if (ticks > count * 2000 + 2400) {
			stop("timeout", "timeout after " + ticks + " ticks with " + countLogs(bot) + "/" + target + " logs");
			return;
		}
		// A good player does not stop halfway up a trunk: finish the tree in hand
		// before reporting success, even when the count is already reached.
		if (countLogs(bot) >= target && child == null && queue.isEmpty() && currentTree == null) {
			finish(true, null);
			return;
		}

		if (child != null) {
			child.tick(bot);
			if (ticks - childSince > 20 * 60) {
				child.cancel(bot);
				child = null;
				failedBreaks++;
			} else if (child.isDone()) {
				boolean childFailed = child.isFailed();
				child = null;
				if (sweepPending) {
					sweepPending = false;
				} else if (childFailed) {
					// One unreachable block must not abort the skill: the other logs
					// of the tree are still worth it. Whether the tree is really left
					// floating is measured at the end of the tree, not guessed here.
					failedBreaks++;
				} else {
					mined++;
				}
			}
			return;
		}

		if (!queue.isEmpty()) {
			BlockPos next = queue.poll();
			BlockState state = bot.level().getBlockState(next);
			if (!state.is(BlockTags.LOGS)) {
				return;
			}
			child = new MineBlockTask(next);
			childSince = ticks;
			return;
		}

		if (currentTree != null) {
			treesFelled++;
			floating += countLogsLeft(bot, currentLogs);
			currentTree = null;
			currentLogs = List.of();
			sweepPending = true;
			child = new CollectItemsTask(6);
			childSince = ticks;
			return;
		}

		BlockPos tree = findTree(bot);
		if (tree == null) {
			if (radiusIndex < RADII.length - 1) {
				radiusIndex++;
				return;
			}
			stop("no_source", "no natural tree within " + RADII[RADII.length - 1] + " blocks of "
				+ bot.blockPosition().toShortString());
			return;
		}
		tried.add(tree);
		currentTree = tree;
		List<BlockPos> logs = TreeFeller.collect(TreeFeller.of(bot.level()), tree, GatherWoodTask::isLogId);
		if (logs.isEmpty()) {
			currentTree = null;
			return;
		}
		currentLogs = logs;
		queue = new ArrayDeque<>(logs);
	}

	/** Logs of the tree that are still standing — the honest "floating" number. */
	private static int countLogsLeft(AIBrainPlayer bot, List<BlockPos> logs) {
		int left = 0;
		for (BlockPos pos : logs) {
			if (bot.level().getBlockState(pos).is(BlockTags.LOGS)) {
				left++;
			}
		}
		return left;
	}

	private static boolean isLogId(String id) {
		return id.endsWith("_log") || id.endsWith("_wood") || id.endsWith("_stem") || id.endsWith("_hyphae");
	}

	/** Nearest natural tree base inside the current radius, preferring the cheapest path. */
	private BlockPos findTree(AIBrainPlayer bot) {
		int radius = RADII[radiusIndex];
		List<BlockPos> logs = BlockScan.find(bot.level(), bot.blockPosition(), radius,
			state -> state.is(BlockTags.LOGS), 256);
		List<BlockPos> candidates = new ArrayList<>();
		TreeFeller.Blocks view = TreeFeller.of(bot.level());
		for (BlockPos pos : logs) {
			if (candidates.size() >= CANDIDATES) {
				break;
			}
			if (tried.contains(pos) || bot.level().getBlockState(pos.below()).is(BlockTags.LOGS)) {
				continue;
			}
			if (!TreeFeller.isNaturalTree(view, pos, GatherWoodTask::isLogId)) {
				continue;
			}
			candidates.add(pos);
		}
		if (candidates.isEmpty()) {
			return null;
		}
		BlockPos best = null;
		int bestLength = Integer.MAX_VALUE;
		for (BlockPos candidate : candidates) {
			List<Navigator.Step> route = Navigator.findRoute(bot.level(), bot, bot.blockPosition(),
				candidate.above());
			if (route != null && route.size() < bestLength) {
				bestLength = route.size();
				best = candidate;
			}
		}
		return best != null ? best : candidates.getFirst();
	}

	private int countLogs(AIBrainPlayer bot) {
		int total = 0;
		for (int slot = 0; slot < bot.getInventory().getContainerSize(); slot++) {
			ItemStack stack = bot.getInventory().getItem(slot);
			if (!stack.isEmpty() && itemFilter.test(stack)) {
				total += stack.getCount();
			}
		}
		return total;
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
		int haveAfter = bot == null ? 0 : countLogs(bot);
		if (bot != null && !currentLogs.isEmpty()) {
			// Stopped in the middle of a tree: those logs count as standing too.
			floating += countLogsLeft(bot, currentLogs);
			currentLogs = List.of();
		}
		int gained = haveBefore < 0 ? 0 : haveAfter - haveBefore;
		JsonObject json = new JsonObject();
		json.addProperty("ok", ok && gained >= count);
		json.addProperty("skill", "gather_wood");
		json.addProperty("wanted", count);
		json.addProperty("have_before", Math.max(0, haveBefore));
		json.addProperty("have_after", haveAfter);
		json.addProperty("gained", gained);
		json.addProperty("stopped", stopped);
		json.addProperty("error", message == null ? (ok ? null : "") : message);
		json.addProperty("ticks", ticks);
		json.addProperty("trees_felled", treesFelled);
		json.addProperty("floating_logs_left", floating);
		json.addProperty("failed_breaks", failedBreaks);
		json.addProperty("interrupts", 0);
		json.addProperty("llm_calls", 0);
		result = json.toString();
		AIBrainMod.LOGGER.info(
			"GatherWoodTask {}: gained {}/{} logs, {} trees, {} logs still standing, {} failed breaks",
			ok ? "ok" : "failed", gained, count, treesFelled, floating, failedBreaks);
	}

	@Override
	public boolean isDone() {
		return done;
	}

	@Override
	public boolean isFailed() {
		return failed || (done && result != null && result.contains("\"ok\":false"));
	}

	@Override
	public String status() {
		AIBrainPlayer bot = gg.kai.aibrain.bot.BotManager.getBot();
		int have = bot == null ? 0 : countLogs(bot);
		return "gather_wood[" + have + "/" + (target == 0 ? count : target) + " logs"
			+ (currentTree != null ? ", tree " + currentTree.toShortString() : "")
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
