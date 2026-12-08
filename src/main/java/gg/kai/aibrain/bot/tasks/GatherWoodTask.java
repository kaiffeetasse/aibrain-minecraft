package gg.kai.aibrain.bot.tasks;

import com.google.gson.JsonArray;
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
import gg.kai.aibrain.bot.BotActions;
import gg.kai.aibrain.bot.BotTask;
import gg.kai.aibrain.bot.InventoryTools;
import gg.kai.aibrain.bot.Navigator;
import gg.kai.aibrain.skill.TreeFeller;
import gg.kai.aibrain.util.BlockScan;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.resources.Identifier;
import net.minecraft.world.item.Item;
import net.minecraft.world.phys.Vec3;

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
	/** A pillar of at most this many blocks is worth building for one tree. */
	static final int MAX_COLUMN = 24;
	/**
	 * Blocks a player would use to pillar up. Deliberately worthless material:
	 * dirt, gravel, granite, cobblestone. Sand is left out because it falls.
	 */
	private static final String[] FILLERS = {
		"minecraft:dirt", "minecraft:coarse_dirt", "minecraft:gravel", "minecraft:cobblestone",
		"minecraft:cobbled_deepslate", "minecraft:granite", "minecraft:andesite", "minecraft:diorite",
		"minecraft:netherrack", "minecraft:stone",
	};

	private final int count;
	private final int startRadius;
	private final Predicate<ItemStack> itemFilter;
	private final Set<BlockPos> tried = new HashSet<>();
	/** Logs a pillar could not reach either: retried at most once. */
	private final Set<BlockPos> gaveUp = new HashSet<>();
	/** Filler blocks this skill placed and still has to remove. */
	private final List<BlockPos> column = new ArrayList<>();
	private final List<TreeReport> trees = new ArrayList<>();

	private int haveBefore = -1;
	private int target;
	private int ticks;
	private int radiusIndex;
	private int treesFelled;
	private int mined;
	private int floating;
	private int failedBreaks;
	private int columnsBuilt;
	private List<BlockPos> currentLogs = List.of();
	private BlockPos currentTree;
	private boolean sweepPending;
	private Deque<BlockPos> queue = new ArrayDeque<>();
	private BotTask child;
	private int childSince;
	private BlockPos mineTarget;
	private BlockPos climbTarget;
	private int climbTicks;
	private boolean tearingDown;
	private Deque<BlockPos> tearDown = new ArrayDeque<>();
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
		// (including the temporary pillar) before reporting success, even when the
		// count is already reached.
		if (countLogs(bot) >= target && child == null && queue.isEmpty() && currentTree == null
			&& climbTarget == null && !tearingDown) {
			finish(true, null);
			return;
		}

		// The pillar is part of the tree: climb first, tear it down afterwards.
		if (tearingDown) {
			tickTeardown(bot);
			return;
		}
		if (climbTarget != null) {
			tickClimb(bot);
			return;
		}

		if (child != null) {
			child.tick(bot);
			if (ticks - childSince > 20 * 60) {
				child.cancel(bot);
				child = null;
				mineTarget = null;
				failedBreaks++;
			} else if (child.isDone()) {
				boolean childFailed = child.isFailed();
				String childStatus = child.status();
				BlockPos attempted = mineTarget;
				child = null;
				mineTarget = null;
				if (sweepPending) {
					sweepPending = false;
				} else if (childFailed) {
					// One unreachable block must not abort the skill: the other logs
					// of the tree are still worth it. A log above the reachable
					// height is exactly what the pillar (step 2b) is for.
					if (attempted != null && !gaveUp.contains(attempted)
						&& childStatus.contains("no standable spot") && canClimb(bot, attempted)) {
						climbTarget = attempted;
						climbTicks = 0;
					} else {
						failedBreaks++;
					}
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
			mineTarget = next;
			childSince = ticks;
			return;
		}

		if (currentTree != null) {
			treesFelled++;
			int left = countLogsLeft(bot, currentLogs);
			floating += left;
			trees.add(new TreeReport(currentTree, currentLogs.size(), left));
			currentTree = null;
			currentLogs = List.of();
			sweepPending = true;
			if (!column.isEmpty()) {
				startTeardown();
				return;
			}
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

	// --- pillar from filler material (TOK-2 step 2b) -------------------------

	/**
	 * Geometry of the pillar: it grows in the bot's own cell, so the log must lie
	 * above the feet and at most three blocks away horizontally. Pure, unit-tested.
	 */
	static boolean columnCanReach(BlockPos feet, BlockPos log) {
		return log.getY() > feet.getY()
			&& Math.abs(log.getX() - feet.getX()) <= 3
			&& Math.abs(log.getZ() - feet.getZ()) <= 3;
	}

	/**
	 * A pillar only helps for a log above the feet that lies within three blocks
	 * horizontally: the column grows in the bot's own cell.
	 */
	boolean canClimb(AIBrainPlayer bot, BlockPos log) {
		BlockPos feet = bot.blockPosition();
		if (!columnCanReach(feet, log)) {
			return false;
		}
		if (column.size() + 1 >= MAX_COLUMN) {
			return false;
		}
		if (fillerItem(bot) == null) {
			return false;
		}
		return BotActions.isPassable(bot.level(), feet.above())
			&& BotActions.isPassable(bot.level(), feet.above(2));
	}

	/** Cheapest filler the bot actually carries; null means "no pillar today". */
	static Item fillerItem(AIBrainPlayer bot) {
		for (String id : FILLERS) {
			Item item = BuiltInRegistries.ITEM.getOptional(Identifier.parse(id)).orElse(null);
			if (item != null && InventoryTools.count(bot, item) > 0) {
				return item;
			}
		}
		return null;
	}

	/**
	 * One pillar block per tick: jump off the ground and place the filler into the
	 * cell the feet just left — the same motion a player uses to pillar up. The
	 * jump is kinematic like every other move of this body, so both happen in one
	 * tick; otherwise gravity pulls the bot back into the target cell and vanilla
	 * refuses to place a block inside the player.
	 */
	private void tickClimb(AIBrainPlayer bot) {
		BlockPos feet = bot.blockPosition();
		if (MineBlockTask.inReachFrom(feet, climbTarget)) {
			// Back into the tree queue: the log is mined by the normal path.
			queue.addFirst(climbTarget);
			climbTarget = null;
			return;
		}
		climbTicks++;
		if (climbTicks > 600 || !canClimb(bot, climbTarget)) {
			giveUpOnClimb();
			return;
		}
		Item filler = fillerItem(bot);
		if (filler == null || !InventoryTools.select(bot, filler)) {
			giveUpOnClimb();
			return;
		}
		double feetY = feet.getY();
		double x = bot.getX();
		double z = bot.getZ();
		bot.setPos(x, feetY + 1.05, z);
		bot.setDeltaMovement(Vec3.ZERO);
		boolean invoked = BotActions.placeBlock(bot, feet);
		if (invoked && !bot.level().getBlockState(feet).isAir()) {
			column.add(feet);
			columnsBuilt++;
			bot.setPos(x, feetY + 1.0, z);
			bot.setDeltaMovement(Vec3.ZERO);
			bot.setOnGround(true);
			bot.resetFallDistance();
			return;
		}
		// Vanilla refused the placement: stand still again and report honestly.
		bot.setPos(x, feetY, z);
		bot.setDeltaMovement(Vec3.ZERO);
		giveUpOnClimb();
	}

	private void giveUpOnClimb() {
		if (climbTarget != null) {
			gaveUp.add(climbTarget);
			failedBreaks++;
			queue.addFirst(climbTarget);
		}
		climbTarget = null;
	}

	/** Removes the pillar from the top down, one block per landing. */
	private void startTeardown() {
		tearingDown = true;
		tearDown = new ArrayDeque<>();
		for (int i = column.size() - 1; i >= 0; i--) {
			tearDown.add(column.get(i));
		}
	}

	private void tickTeardown(AIBrainPlayer bot) {
		if (child != null) {
			child.tick(bot);
			if (child.isDone()) {
				child = null;
			}
			return;
		}
		while (!tearDown.isEmpty()) {
			BlockPos cell = tearDown.poll();
			if (bot.level().getBlockState(cell).isAir()) {
				continue;
			}
			// Standing on the block being mined is the intended move: breaking it
			// drops the bot exactly one block, which is a safe landing.
			child = new MineBlockTask(cell);
			childSince = ticks;
			return;
		}
		column.clear();
		tearingDown = false;
		child = new CollectItemsTask(6);
		childSince = ticks;
	}

	private static boolean isLogId(String id) {
		return id.endsWith("_log") || id.endsWith("_wood") || id.endsWith("_stem") || id.endsWith("_hyphae");
	}

	/** One felled tree, as reported in the skill JSON (for the AC8 block probe). */
	record TreeReport(BlockPos base, int logs, int left) {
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
		json.addProperty("columns_built", columnsBuilt);
		json.addProperty("column_left", column.size());
		JsonArray treeJson = new JsonArray();
		for (TreeReport tree : trees) {
			JsonObject entry = new JsonObject();
			entry.addProperty("base", tree.base().getX() + "," + tree.base().getY() + "," + tree.base().getZ());
			entry.addProperty("logs", tree.logs());
			entry.addProperty("left", tree.left());
			treeJson.add(entry);
		}
		json.add("trees", treeJson);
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
