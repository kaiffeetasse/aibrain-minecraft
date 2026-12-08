package gg.kai.aibrain.bot.tasks;

import com.google.gson.JsonObject;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.resources.Identifier;
import net.minecraft.world.item.Item;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.state.BlockState;

import java.util.function.Predicate;

import gg.kai.aibrain.AIBrainMod;
import gg.kai.aibrain.bot.AIBrainPlayer;
import gg.kai.aibrain.bot.BotTask;
import gg.kai.aibrain.bot.InventoryTools;
import gg.kai.aibrain.skill.DropTable;
import gg.kai.aibrain.skill.HarvestRules;
import gg.kai.aibrain.util.BlockScan;

/**
 * Deterministic macro skill "mine N drops of a block or tag" (TOK-2 step 3).
 *
 * <p>The goal is the <b>drop item</b>, counted in the inventory — 10 stone are
 * measured as 10 cobblestone. Only blocks with at least one open side are
 * candidates (no cube scan through rock), and a missing tool stops with
 * {@code stopped:"no_tool"} plus {@code needs}, instead of spinning.</p>
 */
public final class MineResourceTask implements BotTask {
	private final String spec;
	private final Predicate<BlockState> filter;
	private final String dropId;
	private final Item dropItem;
	private final int count;
	private final int radius;
	private final java.util.Set<BlockPos> skipped = new java.util.HashSet<>();

	private int haveBefore = -1;
	private int target;
	private int ticks;
	private int mined;
	private int failedBlocks;
	private BlockPos current;
	private BotTask child;
	private int childSince;
	private boolean done;
	private boolean failed;
	private String stopped;
	private String error;
	private String result;

	public MineResourceTask(String spec, Predicate<BlockState> filter, String dropId, int count, int radius) {
		this.spec = spec;
		this.filter = filter;
		this.dropId = dropId.contains(":") ? dropId : "minecraft:" + dropId;
		this.dropItem = BuiltInRegistries.ITEM.getOptional(Identifier.parse(this.dropId)).orElse(null);
		this.count = Math.max(1, Math.min(256, count));
		this.radius = Math.max(8, Math.min(96, radius));
	}

	public String dropId() {
		return dropId;
	}

	@Override
	public void tick(AIBrainPlayer bot) {
		if (done) {
			return;
		}
		ticks++;
		if (haveBefore < 0) {
			haveBefore = dropItem == null ? 0 : InventoryTools.count(bot, dropItem);
			target = haveBefore + count;
		}
		if (ticks > count * 2000 + 2400) {
			stop("timeout", "timeout after mining " + mined + "/" + count + " " + spec);
			return;
		}
		if (dropItem != null && InventoryTools.count(bot, dropItem) >= target) {
			finish(true, null);
			return;
		}

		if (child != null) {
			child.tick(bot);
			if (ticks - childSince > 20 * 30) {
				child.cancel(bot);
				child = null;
				if (current != null) {
					skipped.add(current);
				}
				current = null;
				failedBlocks++;
				if (failedBlocks >= 5) {
					stop("unreachable", "5 blocks could not be mined within 30 s each");
				}
				return;
			}
			if (child.isDone()) {
				boolean childFailed = child.isFailed();
				String detail = child.status();
				BlockPos attempted = current;
				child = null;
				current = null;
				if (childFailed) {
					// One block the bot cannot reach must not throw away the other
					// seven (B5 sand, 2026-12-08 09:23: the first sand block sat on
					// a slope the walker could not climb and the skill stopped with
					// 0/8 although a whole beach stood around). Blacklist it and try
					// the next candidate.
					failedBlocks++;
					if (attempted != null) {
						skipped.add(attempted);
					}
					if (failedBlocks >= 5) {
						stop("unreachable", "5 blocks could not be mined, last: " + detail);
					}
					return;
				}
				mined++;
			}
			return;
		}

		BlockPos next = findNext(bot);
		if (next == null) {
			stop("no_source", "no " + spec + " with an open side within " + radius + " blocks of "
				+ bot.blockPosition().toShortString()
				+ (spec.contains("ore") ? "; hint: use stripmine for ores below the surface" : ""));
			return;
		}
		BlockState state = bot.level().getBlockState(next);
		var tool = HarvestRules.minimumTool(state);
		if (tool.isPresent() && !hasTool(bot, tool.get())) {
			stop("no_tool", "no correct tool for " + spec + " (needs "
				+ BuiltInRegistries.ITEM.getKey(tool.get()) + ")");
			return;
		}
		current = next;
		child = new MineBlockTask(next);
		childSince = ticks;
	}

	private BlockPos findNext(AIBrainPlayer bot) {
		return BlockScan.findWhere(bot.level(), bot.blockPosition(), radius,
			(pos, state) -> filter.test(state) && exposed(bot, pos), 1).stream()
			.findFirst().orElse(null);
	}

	/** A candidate must touch air on at least one side — no x-ray through solid rock. */
	private static boolean exposed(AIBrainPlayer bot, BlockPos pos) {
		for (Direction direction : Direction.values()) {
			if (bot.level().getBlockState(pos.relative(direction)).isAir()) {
				return true;
			}
		}
		return false;
	}

	private static boolean hasTool(AIBrainPlayer bot, Item tool) {
		return InventoryTools.count(bot, tool) > 0;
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
		int haveAfter = bot == null || dropItem == null ? 0 : InventoryTools.count(bot, dropItem);
		int gained = haveBefore < 0 ? 0 : haveAfter - haveBefore;
		JsonObject json = new JsonObject();
		json.addProperty("ok", ok && gained >= count);
		json.addProperty("skill", "mine_resource");
		json.addProperty("block", spec);
		json.addProperty("item", dropId);
		json.addProperty("wanted", count);
		json.addProperty("have_before", Math.max(0, haveBefore));
		json.addProperty("have_after", haveAfter);
		json.addProperty("gained", gained);
		json.addProperty("stopped", stopped);
		json.addProperty("error", message == null ? "" : message);
		json.addProperty("ticks", ticks);
		json.addProperty("llm_calls", 0);
		result = json.toString();
		AIBrainMod.LOGGER.info("MineResourceTask {}: gained {}/{} {}", ok ? "ok" : "failed", gained, count, dropId);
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
		return "mine_resource[" + spec + " -> " + dropId + " " + mined + "/" + count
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
