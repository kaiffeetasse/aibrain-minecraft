package gg.kai.aibrain.bot.tasks;

import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.Items;

import java.util.ArrayDeque;
import java.util.Deque;

import gg.kai.aibrain.AIBrainMod;
import gg.kai.aibrain.bot.AIBrainPlayer;
import gg.kai.aibrain.bot.BotTask;
import gg.kai.aibrain.bot.InventoryTools;

/**
 * Obtains N of an item by picking a deterministic source: inventory first,
 * then a block that drops it, then a mob that drops it. This mirrors the
 * "item catalogue" idea from Altoclef: the model asks for an item, the mod
 * knows how to get it, instead of the model inventing a chain of actions.
 */
public final class EnsureItemTask implements BotTask {
	private final Item item;
	private final String label;
	private final int wanted;
	private BotTask child;
	private final Deque<BotTask> children = new ArrayDeque<>();
	private int ticks;
	private boolean done;
	private boolean failed;
	private String reason = "";
	private String result;
	private int stage;

	public EnsureItemTask(Item item, int wanted) {
		this.item = item;
		this.wanted = Math.max(1, wanted);
		this.label = BuiltInRegistries.ITEM.getKey(item).toString();
	}

	@Override
	public void tick(AIBrainPlayer bot) {
		if (done) {
			return;
		}
		ticks++;
		if (ticks > 20 * 60 * 6) {
			finish(false, "timeout obtaining " + label);
			return;
		}

		if (stage == 0) {
			int have = InventoryTools.count(bot, item);
			if (have >= wanted) {
				finish(true, "already had " + have + " " + label);
				return;
			}
			int deficit = wanted - have;
			plan(bot, deficit);
			if (children.isEmpty() && child == null) {
				finish(false, "no known source for " + label + " (not in inventory, no block or mob drop mapping)");
				return;
			}
			stage = 1;
		}

		if (child == null) {
			child = children.poll();
			if (child == null) {
				int have = InventoryTools.count(bot, item);
				boolean ok = have >= wanted;
				finish(ok, ok ? "collected " + have + " " + label : "only " + have + "/" + wanted + " " + label);
				return;
			}
		}
		child.tick(bot);
		if (child.isDone()) {
			if (child.isFailed()) {
				finish(false, "source step failed: " + child.status());
				return;
			}
			child = null;
		}
	}

	private void plan(AIBrainPlayer bot, int deficit) {
		net.minecraft.world.level.block.Block source = sourceBlockFor(item);
		if (source != null) {
			children.add(MineNearestTask.ofBlock(source, deficit, 48));
			return;
		}
		String mob = mobFor(item);
		if (mob != null) {
			children.add(new AttackTask(mob, false, Math.max(1, (deficit + 1) / 2)));
			return;
		}
	}

	private static net.minecraft.world.level.block.Block sourceBlockFor(Item item) {
		net.minecraft.resources.Identifier id = BuiltInRegistries.ITEM.getKey(item);
		net.minecraft.world.level.block.Block block = BuiltInRegistries.BLOCK.getValue(id);
		if (block == null || block == net.minecraft.world.level.block.Blocks.AIR) {
			return null;
		}
		// Only blocks that actually drop the item itself (or its smelt input).
		if (item == Items.DIRT) {
			return net.minecraft.world.level.block.Blocks.GRASS_BLOCK;
		}
		if (item == Items.COBBLESTONE) {
			return net.minecraft.world.level.block.Blocks.STONE;
		}
		if (item == Items.COAL) {
			return net.minecraft.world.level.block.Blocks.COAL_ORE;
		}
		if (item == Items.RAW_IRON) {
			return net.minecraft.world.level.block.Blocks.IRON_ORE;
		}
		return block;
	}

	private static String mobFor(Item item) {
		if (item == Items.BONE || item == Items.BONE_MEAL) {
			return "minecraft:skeleton";
		}
		if (item == Items.STRING || item == Items.SPIDER_EYE) {
			return "minecraft:spider";
		}
		if (item == Items.ROTTEN_FLESH) {
			return "minecraft:zombie";
		}
		if (item == Items.GUNPOWDER) {
			return "minecraft:creeper";
		}
		return null;
	}

	private void finish(boolean ok, String message) {
		done = true;
		failed = !ok;
		reason = message;
		result = "{\"ok\":" + ok + ",\"item\":\"" + label + "\",\"wanted\":" + wanted
			+ ",\"detail\":\"" + message.replace("\"", "'") + "\"}";
		AIBrainMod.LOGGER.info("EnsureItemTask {}: {}", ok ? "ok" : "failed", message);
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
		return "ensure[" + label + (reason.isBlank() ? "" : ": " + reason) + "]";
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
		done = true;
	}
}
