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
	/**
	 * When false the task breaks the block and stops without walking to the
	 * drops. The callers that own the walk (gather_wood standing on its pillar)
	 * collect everything later with one {@link CollectItemsTask}; chasing every
	 * drop on the ground is what used to pull the bot off the pillar after each
	 * log (measured 2026-12-08: column restarted at the ground every trunk).
	 */
	private final boolean collectDrops;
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
		this(target, true);
	}

	public MineBlockTask(BlockPos target, boolean collectDrops) {
		this.target = target.immutable();
		this.collectDrops = collectDrops;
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
			breakTicks = ticks;
			ticks = 0;
			if (!collectDrops) {
				// The owner collects at the end: walking to the ground now would
				// leave the pillar and force a new one (TOK-2 AC8).
				note = "drops left for the caller to collect";
				finish(true, null);
				return;
			}
			phase = Phase.COLLECT;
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
			if (breakTicks > 0) {
				AIBrainMod.LOGGER.info("MineBlockTask broke {} in {} ticks{}", target.toShortString(), breakTicks,
					phase == Phase.COLLECT ? ", collected after " + ticks + " ticks" : "");
			} else {
				AIBrainMod.LOGGER.info("MineBlockTask {} was already air", target.toShortString());
			}
		} else {
			AIBrainMod.LOGGER.warn("MineBlockTask failed: {}", reason);
		}
	}

	/** A standable block adjacent to the target, preferring the same height. */
	public static BlockPos findStandSpot(ServerLevel level, BlockPos target) {
		return findStandSpot(level, target, pos -> false);
	}

	private static final int[][] DIAGONALS = {{1, 1}, {-1, 1}, {1, -1}, {-1, -1}};

	/** Eye height and vanilla block reach; a jump lifts the eyes another ~1.2 blocks. */
	private static final double EYE_HEIGHT = 1.62;
	private static final double BLOCK_REACH = 4.4;

	/**
	 * Same, but skips candidates the caller rejects. BuildBoxTask uses this to
	 * never park the bot inside the box it is building: vanilla refuses to place
	 * a block into an entity, so the bot's own column stays air and the shell
	 * ends with gaps (measured 2026-12-06: 2 gaps in an otherwise complete box).
	 */
	public static BlockPos findStandSpot(ServerLevel level, BlockPos target, java.util.function.Predicate<BlockPos> reject) {
		// Standing on the ground next to a trunk must work for the logs above it:
		// vanilla reach is measured from the eyes, so a spot up to four blocks lower
		// still reaches the block. Only the same-height search used to exist, which
		// made every log above the base of a tree "no standable spot" (TOK-2 AC8).
		for (int dy = 0; dy >= -4; dy--) {
			for (Direction direction : Direction.Plane.HORIZONTAL) {
				BlockPos candidate = target.offset(direction.getStepX(), dy, direction.getStepZ());
				if (!reject.test(candidate) && isStandable(level, candidate) && inReachFrom(candidate, target)) {
					return candidate;
				}
			}
			for (int[] diagonal : DIAGONALS) {
				BlockPos candidate = target.offset(diagonal[0], dy, diagonal[1]);
				if (!reject.test(candidate) && isStandable(level, candidate) && inReachFrom(candidate, target)) {
					return candidate;
				}
			}
		}
		if (!reject.test(target.above()) && isStandable(level, target.above())) {
			return target.above();
		}
		return null;
	}

	/** Eye-to-block-centre distance, the same quantity vanilla uses for interaction range. */
	static boolean inReachFrom(BlockPos stand, BlockPos target) {
		double dx = (target.getX() + 0.5) - (stand.getX() + 0.5);
		double dy = (target.getY() + 0.5) - (stand.getY() + EYE_HEIGHT);
		double dz = (target.getZ() + 0.5) - (stand.getZ() + 0.5);
		return dx * dx + dy * dy + dz * dz <= BLOCK_REACH * BLOCK_REACH;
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
