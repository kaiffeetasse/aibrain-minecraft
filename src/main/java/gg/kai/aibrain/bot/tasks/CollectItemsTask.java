package gg.kai.aibrain.bot.tasks;

import net.minecraft.world.entity.item.ItemEntity;

import java.util.List;

import gg.kai.aibrain.AIBrainMod;
import gg.kai.aibrain.bot.AIBrainPlayer;
import gg.kai.aibrain.bot.BotActions;
import gg.kai.aibrain.bot.BotTask;

/** Walks to dropped items in range and picks them up. */
public final class CollectItemsTask implements BotTask {
	private final double radius;
	private int ticks;
	private int collected;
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
		if (ticks > 20 * 30) {
			finish(bot);
			return;
		}
		List<ItemEntity> drops = bot.level().getEntitiesOfClass(ItemEntity.class,
			bot.getBoundingBox().inflate(radius));
		if (drops.isEmpty()) {
			// entity index lags one tick after a kill or break
			if (ticks > 25) {
				finish(bot);
			}
			return;
		}
		ItemEntity nearest = drops.getFirst();
		for (ItemEntity drop : drops) {
			if (drop.position().distanceToSqr(bot.position()) < nearest.position().distanceToSqr(bot.position())) {
				nearest = drop;
			}
		}
		if (nearest.position().distanceTo(bot.position()) <= 2.0) {
			BotActions.pickupNearbyItems(bot, 3.0);
			collected = BotActions.countAllItems(bot);
		} else {
			BotActions.stepToward(bot, nearest.position(), 0.3);
		}
	}

	private void finish(AIBrainPlayer bot) {
		done = true;
		collected = BotActions.countAllItems(bot);
		result = "{\"ok\":true,\"items\":" + collected + "}";
		AIBrainMod.LOGGER.info("CollectItemsTask finished after {} ticks", ticks);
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
		return "collect[ticks=" + ticks + "]";
	}

	@Override
	public String resultJson() {
		return result;
	}
}
