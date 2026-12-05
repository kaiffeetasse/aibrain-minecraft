package gg.kai.aibrain.bot.tasks;

import net.minecraft.core.BlockPos;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.state.BlockState;

import java.util.function.Predicate;

import gg.kai.aibrain.AIBrainMod;
import gg.kai.aibrain.bot.AIBrainPlayer;
import gg.kai.aibrain.bot.BotTask;
import gg.kai.aibrain.util.BlockScan;

/**
 * Mines N blocks of one type, nearest first. One tool call replaces a long
 * chain of "scan, walk, mine" steps, which is what makes the agent fast.
 */
public final class MineNearestTask implements BotTask {
	private final Predicate<BlockState> filter;
	private final String label;
	private final int wanted;
	private final int searchRadius;
	private int mined;
	private int ticks;
	private int currentSince;
	private MineBlockTask current;
	private boolean done;
	private boolean failed;
	private String reason = "";
	private String result;

	public MineNearestTask(String label, Predicate<BlockState> filter, int wanted, int searchRadius) {
		this.label = label;
		this.filter = filter;
		this.wanted = Math.max(1, wanted);
		this.searchRadius = Math.max(4, Math.min(48, searchRadius));
	}

	public static MineNearestTask ofBlock(Block block, int wanted, int searchRadius) {
		return new MineNearestTask(block.builtInRegistryHolder().key().identifier().toString(),
			state -> state.is(block), wanted, searchRadius);
	}

	@Override
	public void tick(AIBrainPlayer bot) {
		if (done) {
			return;
		}
		ticks++;
		if (ticks > wanted * 1800 + 400) {
			fail("timeout after mining " + mined + "/" + wanted + " " + label);
			return;
		}
		if (current != null && ticks - currentSince > 400) {
			fail("stuck mining " + label + " for 20s, aborting");
			return;
		}

		if (current == null) {
			BlockPos target = BlockScan.nearest(bot.level(), bot.blockPosition(), searchRadius, filter);
			if (target == null) {
				if (mined > 0) {
					finish(true, mined + " mined, no further " + label + " within " + searchRadius + " blocks");
				} else {
					fail("no " + label + " within " + searchRadius + " blocks of " + bot.blockPosition().toShortString());
				}
				return;
			}
			BlockState state = bot.level().getBlockState(target);
			if (!canHarvest(bot, state)) {
				// Never spin on a block the current inventory cannot drop.
				fail("cannot mine " + label + " at " + target.toShortString()
					+ ": no correct tool in inventory (needs a pickaxe for stone/ores)");
				return;
			}
			current = new MineBlockTask(target);
			currentSince = ticks;
		}

		current.tick(bot);
		if (current.isDone()) {
			if (current.isFailed()) {
				fail("mining " + label + " failed: " + current.status());
				return;
			}
			mined++;
			current = null;
			if (mined >= wanted) {
				finish(true, "mined " + mined + " " + label);
			}
		}
	}

	private void finish(boolean ok, String message) {
		done = true;
		failed = !ok;
		reason = ok ? message : message;
		result = String.format("{\"ok\":%s,\"mined\":%d,\"wanted\":%d,\"block\":\"%s\",\"detail\":\"%s\"}",
			ok, mined, wanted, label, message.replace("\"", "'"));
		AIBrainMod.LOGGER.info("MineNearestTask {}: {}", ok ? "ok" : "failed", message);
	}

	private void fail(String why) {
		finish(false, why);
	}

	/** True when some inventory stack can actually drop this block. */
	private static boolean canHarvest(AIBrainPlayer bot, BlockState state) {
		if (!state.requiresCorrectToolForDrops()) {
			return true;
		}
		for (int slot = 0; slot < bot.getInventory().getContainerSize(); slot++) {
			var stack = bot.getInventory().getItem(slot);
			if (!stack.isEmpty() && stack.isCorrectToolForDrops(state)) {
				return true;
			}
		}
		return false;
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
		return "mine_nearest[" + label + " " + mined + "/" + wanted + (reason.isBlank() ? "" : ": " + reason) + "]";
	}

	@Override
	public String resultJson() {
		return result;
	}

	@Override
	public void cancel(AIBrainPlayer bot) {
		if (current != null) {
			current.cancel(bot);
		}
		done = true;
	}
}
