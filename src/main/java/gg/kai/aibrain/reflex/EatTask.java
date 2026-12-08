package gg.kai.aibrain.reflex;

import net.minecraft.core.component.DataComponents;
import net.minecraft.world.item.ItemStack;

import gg.kai.aibrain.AIBrainMod;
import gg.kai.aibrain.bot.AIBrainPlayer;
import gg.kai.aibrain.bot.BotTask;

/**
 * EAT reflex (TOK-3): eats the best food in the pack until hunger is restored.
 * Deterministic and bounded; the interrupted task is resumed by the
 * TaskManager, not by this task.
 */
public final class EatTask implements BotTask {
	private static final int MAX_TICKS = 20 * 10;

	private int ticks;
	private int eaten;
	private boolean done;
	private boolean failed;
	private String result;

	@Override
	public void tick(AIBrainPlayer bot) {
		if (done) {
			return;
		}
		ticks++;
		if (bot.getFoodData().getFoodLevel() >= 20 || ticks > MAX_TICKS) {
			finish(true, ticks > MAX_TICKS ? "timeout" : "fed");
			return;
		}
		if (ticks % 5 != 0) {
			// finishUsingItem is instant for our body; pace it so one bite per
			// quarter second instead of emptying the whole stack in one tick.
			return;
		}
		int slot = bestFoodSlot(bot);
		if (slot < 0) {
			finish(eaten > 0, eaten > 0 ? "no food left" : "no food in inventory");
			return;
		}
		bot.getInventory().setSelectedSlot(slot < 9 ? slot : bot.getInventory().getSelectedSlot());
		ItemStack stack = bot.getInventory().getItem(slot);
		stack.finishUsingItem(bot.level(), bot);
		if (stack.isEmpty()) {
			bot.getInventory().setItem(slot, ItemStack.EMPTY);
		}
		eaten++;
		AIBrainMod.LOGGER.info("EatTask ate {} (food now {})", stack.getItem(),
			bot.getFoodData().getFoodLevel());
	}

	private static int bestFoodSlot(AIBrainPlayer bot) {
		for (int slot = 0; slot < bot.getInventory().getContainerSize(); slot++) {
			ItemStack stack = bot.getInventory().getItem(slot);
			if (!stack.isEmpty() && stack.has(DataComponents.FOOD)) {
				return slot;
			}
		}
		return -1;
	}

	private void finish(boolean ok, String detail) {
		done = true;
		failed = !ok;
		result = "{\"ok\":" + ok + ",\"eaten\":" + eaten + ",\"detail\":\"" + detail.replace("\"", "'") + "\"}";
		AIBrainMod.LOGGER.info("EatTask {}: {} ({} eaten)", ok ? "ok" : "failed", detail, eaten);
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
		return "eat[" + eaten + "]";
	}

	@Override
	public String resultJson() {
		return result;
	}
}