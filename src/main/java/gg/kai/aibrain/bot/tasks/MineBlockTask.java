package gg.kai.aibrain.bot.tasks;

import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.server.level.ServerLevel;

import java.util.List;

import gg.kai.aibrain.AIBrainMod;
import gg.kai.aibrain.bot.AIBrainPlayer;
import gg.kai.aibrain.bot.BlockBreaker;
import gg.kai.aibrain.bot.BotActions;
import gg.kai.aibrain.bot.BotTask;
import gg.kai.aibrain.bot.Navigator;

/**
 * Walks into reach of a block, breaks it with the best available tool and
 * collects the drop. Everything is driven by block positions, never by pixels.
 */
public final class MineBlockTask implements BotTask {
	private enum Phase { REACH, COLLECT }

	private final BlockPos target;
	private final BlockBreaker breaker = new BlockBreaker();
	private Phase phase = Phase.REACH;
	private WalkTask walk;
	private boolean done;
	private boolean failed;
	private String result;
	private String reason = "";
	private int ticks;
	private int breakTicks;
	private String note = "";
	private int collected;

	public MineBlockTask(BlockPos target) {
		this.target = target.immutable();
	}

	/** Air means "already gone" only before our own break; afterwards the drops still need collecting. */
	static boolean finishBecauseAir(boolean targetIsAir, boolean collecting) {
		return targetIsAir && !collecting;
	}

	static final double DROP_RADIUS = 3.0;

	/** A dropped item belongs to this break when it lies within DROP_RADIUS of the broken block's centre. */
	static boolean dropBelongsToBreak(double dropX, double dropY, double dropZ, BlockPos target) {
		double dx = dropX - (target.getX() + 0.5);
		double dy = dropY - (target.getY() + 0.5);
		double dz = dropZ - (target.getZ() + 0.5);
		return dx * dx + dy * dy + dz * dz <= DROP_RADIUS * DROP_RADIUS;
	}

	@Override
	public void tick(AIBrainPlayer bot) {
		if (done) {
			return;
		}
		ticks++;
		ServerLevel level = bot.level();

		if (finishBecauseAir(level.getBlockState(target).isAir(), phase == Phase.COLLECT)) {
			BotActions.pickupNearbyItems(bot, 3.0);
			collected = BotActions.countAllItems(bot);
			finish(true, null);
			return;
		}
		if (ticks > 2400) {
			finish(false, "timeout mining " + target.toShortString());
			return;
		}
		if (phase == Phase.COLLECT) {
			collect(bot);
			return;
		}

		if (!bot.isWithinBlockInteractionRange(target, 1.0)) {
			if (walk == null) {
				BlockPos stand = findStandSpot(level, target);
				if (stand == null) {
					finish(false, "no standable spot next to " + target.toShortString());
					return;
				}
				List<Navigator.Step> path = Navigator.findRoute(level, bot, bot.blockPosition(), stand);
				if (path == null) {
					finish(false, "no path to " + stand.toShortString());
					return;
				}
				walk = WalkTask.route(path, stand);
			}
			walk.tick(bot);
			if (walk.isDone()) {
				if (walk.isFailed()) {
					finish(false, "could not reach block: " + walk.status());
				} else {
					walk = null;
				}
			}
			return;
		}

		if (breaker.target() == null && !breaker.start(bot, target)) {
			finish(false, "cannot break block: " + breaker.error());
			return;
		}
		if (breaker.tick(bot)) {
			if (breaker.isFailed()) {
				finish(false, "break failed: " + breaker.error());
				return;
			}
			phase = Phase.COLLECT;
			breakTicks = ticks;
			ticks = 0;
			if (!BotActions.hasFreeSlot(bot)) {
				collected = BotActions.countAllItems(bot);
				note = "inventory full, drops left";
				finish(true, null);
				return;
			}
			return;
		}
	}

	/** Walks to the dropped items and picks them up like a player would. */
	private void collect(AIBrainPlayer bot) {
		List<net.minecraft.world.entity.item.ItemEntity> drops = bot.level()
			.getEntitiesOfClass(net.minecraft.world.entity.item.ItemEntity.class, bot.getBoundingBox().inflate(8.0),
				e -> dropBelongsToBreak(e.getX(), e.getY(), e.getZ(), target));
		if (ticks > 240) {
			collected = BotActions.countAllItems(bot);
			note = "drops not collected within 240 ticks";
			finish(true, null);
			return;
		}
		if (drops.isEmpty()) {
			// Item entities are indexed a tick after they spawn: do not give up
			// on the first empty poll.
			if (ticks > 30) {
				collected = BotActions.countAllItems(bot);
				finish(true, null);
			}
			return;
		}
		net.minecraft.world.entity.item.ItemEntity nearest = drops.getFirst();
		for (net.minecraft.world.entity.item.ItemEntity drop : drops) {
			if (drop.position().distanceToSqr(bot.position()) < nearest.position().distanceToSqr(bot.position())) {
				nearest = drop;
			}
		}
		if (nearest.position().distanceTo(bot.position()) <= 2.0) {
			BotActions.pickupNearbyItems(bot, 3.0);
		} else {
			BotActions.stepToward(bot, nearest.position(), 0.3);
		}
	}

	private void finish(boolean ok, String why) {
		done = true;
		failed = !ok;
		reason = why == null ? "" : why;
		result = String.format(
			"{\"ok\":%s,\"block\":\"%s\",\"pos\":[%d,%d,%d],\"ticks\":%d%s%s}",
			ok,
			target.toShortString(),
			target.getX(), target.getY(), target.getZ(),
			ticks,
			note.isEmpty() ? "" : ",\"note\":\"" + note + "\"",
			ok ? "" : ",\"error\":\"" + reason.replace("\"", "'") + "\""
		);
		if (ok) {
			AIBrainMod.LOGGER.info("MineBlockTask broke {} in {} ticks, collected after {} ticks",
					target.toShortString(), phase == Phase.COLLECT ? breakTicks : ticks, phase == Phase.COLLECT ? ticks : 0);
		} else {
			AIBrainMod.LOGGER.warn("MineBlockTask failed: {}", reason);
		}
	}

	/** A standable block adjacent to the target, preferring the same height. */
	public static BlockPos findStandSpot(ServerLevel level, BlockPos target) {
		return findStandSpot(level, target, pos -> false);
	}

	/**
	 * Same, but skips candidates the caller rejects. BuildBoxTask uses this to
	 * never park the bot inside the box it is building: vanilla refuses to place
	 * a block into an entity, so the bot's own column stays air and the shell
	 * ends with gaps (measured 2026-12-06: 2 gaps in an otherwise complete box).
	 */
	public static BlockPos findStandSpot(ServerLevel level, BlockPos target, java.util.function.Predicate<BlockPos> reject) {
		for (int dy = 0; dy >= -1; dy--) {
			for (Direction direction : Direction.Plane.HORIZONTAL) {
				BlockPos candidate = target.offset(direction.getStepX(), dy, direction.getStepZ());
				if (!reject.test(candidate) && isStandable(level, candidate)) {
					return candidate;
				}
			}
		}
		if (!reject.test(target.above()) && isStandable(level, target.above())) {
			return target.above();
		}
		return null;
	}

	public static boolean isStandable(ServerLevel level, BlockPos pos) {
		BlockPos below = pos.below();
		boolean ground = !level.getBlockState(below).getCollisionShape(level, below).isEmpty();
		boolean free = level.getBlockState(pos).getCollisionShape(level, pos).isEmpty()
			&& level.getBlockState(pos.above()).getCollisionShape(level, pos.above()).isEmpty();
		return ground && free;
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
		return "mine[" + target.toShortString() + (reason.isBlank() ? "" : ": " + reason) + "]";
	}

	@Override
	public String resultJson() {
		return result;
	}

	@Override
	public void cancel(AIBrainPlayer bot) {
		breaker.cancel(bot);
		if (walk != null) {
			walk.cancel(bot);
		}
		done = true;
	}
}
