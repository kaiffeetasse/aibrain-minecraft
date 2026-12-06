package gg.kai.aibrain.bot.tasks;

import net.minecraft.world.entity.item.ItemEntity;

import java.util.ArrayList;
import java.util.List;

import gg.kai.aibrain.AIBrainMod;
import gg.kai.aibrain.bot.AIBrainPlayer;
import gg.kai.aibrain.bot.BotActions;
import gg.kai.aibrain.bot.BotTask;

/**
 * Walks to dropped items in range and picks them up.
 *
 * <p>Drops can be unreachable (behind a wall, in a ravine, on the other side of
 * lava). An earlier version spun for the full timeout and still reported
 * success, which made the agent retry the same hopeless pickup. Now a drop that
 * does not get closer for 80 ticks is dropped from the list, and the task
 * reports honestly whether the inventory actually grew.</p>
 */
public final class CollectItemsTask implements BotTask {
	private final double radius;
	private final List<Integer> ignored = new ArrayList<>();
	private int ticks;
	private int collected;
	private int startCount = -1;
	private int unreachable;
	private int blockedTicks;
	private String blockedAt = "";
	private double lastDistance = Double.MAX_VALUE;
	private int stallTicks;
	private boolean done;
	private boolean failed;
	private String result;

	public CollectItemsTask(double radius) {
		this.radius = Math.max(2.0, Math.min(24.0, radius));
	}

	@Override
	public void tick(AIBrainPlayer bot) {
		if (done) {
			return;
		}
		ticks++;
		if (startCount < 0) {
			startCount = BotActions.countAllItems(bot);
		}
		if (ticks > 20 * 15) {
			finish(bot, "timeout after " + ticks + " ticks", BotActions.countAllItems(bot) > startCount);
			return;
		}

		List<ItemEntity> drops = bot.level()
			.getEntitiesOfClass(ItemEntity.class, bot.getBoundingBox().inflate(radius))
			.stream()
			.filter(drop -> !ignored.contains(drop.getId()))
			.toList();
		if (drops.isEmpty()) {
			// The entity index lags a tick after a kill or a break.
			if (ticks > 25) {
				finish(bot, ignored.isEmpty() ? "no drops in range" : "unreachable drops skipped",
					BotActions.countAllItems(bot) > startCount);
			}
			return;
		}

		ItemEntity nearest = drops.getFirst();
		for (ItemEntity drop : drops) {
			if (drop.position().distanceToSqr(bot.position()) < nearest.position().distanceToSqr(bot.position())) {
				nearest = drop;
			}
		}
		double distance = nearest.position().distanceTo(bot.position());
		if (distance <= 2.0) {
			int before = BotActions.countAllItems(bot);
			BotActions.pickupNearbyItems(bot, 3.0);
			if (BotActions.countAllItems(bot) == before) {
				// Standing on the drop and still nothing entered the inventory:
				// a full backpack is the normal reason, because
				// ItemEntity.playerTouch only fills the 36 main slots. Name it
				// with the tool that helps instead of burning the timeout.
				if (!BotActions.hasFreeSlot(bot)) {
					finish(bot, "main inventory full (" + BotActions.usedSlots(bot) + "/"
						+ BotActions.mainSlotCount(bot) + " slots): use drop to free a slot first, "
						+ nearest.getItem().getItem() + " stays at " + nearest.blockPosition().toShortString(),
						false);
					return;
				}
				blockedTicks++;
				blockedAt = nearest.blockPosition().toShortString();
				if (blockedTicks > 40) {
					finish(bot, "cannot pick up " + nearest.getItem().getItem() + " at " + blockedAt
						+ " although it is within reach", false);
					return;
				}
			} else {
				blockedTicks = 0;
			}
			stallTicks = 0;
			lastDistance = Double.MAX_VALUE;
			return;
		}

		if (distance >= lastDistance - 0.05) {
			stallTicks++;
		} else {
			stallTicks = 0;
		}
		lastDistance = distance;
		if (stallTicks > 80) {
			ignored.add(nearest.getId());
			unreachable++;
			stallTicks = 0;
			lastDistance = Double.MAX_VALUE;
			AIBrainMod.LOGGER.info("CollectItemsTask skipping unreachable drop {} at {}",
				nearest.getItem().getItem(), nearest.blockPosition().toShortString());
			return;
		}
		BotActions.stepToward(bot, nearest.position(), 0.3);
	}

	private void finish(AIBrainPlayer bot, String detail, boolean ok) {
		done = true;
		collected = BotActions.countAllItems(bot);
		int gained = startCount < 0 ? 0 : collected - startCount;
		boolean full = !BotActions.hasFreeSlot(bot);
		failed = !ok;
		result = String.format(
			"{\"ok\":%s,\"items\":%d,\"gained\":%d,\"unreachable\":%d,\"inventory_full\":%s,\"detail\":\"%s\"}",
			ok, collected, gained, unreachable, full, detail.replace("\"", "'"));
		AIBrainMod.LOGGER.info("CollectItemsTask {} after {} ticks: {}", ok ? "ok" : "failed", ticks, detail);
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
		return "collect[ticks=" + ticks + (unreachable > 0 ? ", skipped=" + unreachable : "") + "]";
	}

	@Override
	public String resultJson() {
		return result;
	}
}
