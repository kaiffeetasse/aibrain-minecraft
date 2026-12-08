package gg.kai.aibrain.reflex;

import java.util.List;
import java.util.function.Predicate;

import net.minecraft.core.BlockPos;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.resources.Identifier;
import net.minecraft.world.item.Item;
import net.minecraft.world.phys.Vec3;

import gg.kai.aibrain.AIBrainMod;
import gg.kai.aibrain.bot.AIBrainPlayer;
import gg.kai.aibrain.bot.BotActions;
import gg.kai.aibrain.bot.BotTask;
import gg.kai.aibrain.bot.InventoryTools;

/**
 * FLEE reflex (TOK-3): runs away from the centre of the threats until no
 * hostile is within {@link #SAFE_DISTANCE} for five seconds.
 *
 * <p>The first cut stepped straight away and walked off every ledge (measured
 * 2026-12-08 20:12: the bot fled off the lab platform, fell to y=103 and died).
 * The direction search now refuses steps without ground within one block and
 * turns up to 90° to both sides before it gives up. When every direction is
 * blocked — a cliff, a wall, a corner — and the bot carries filler, it pillars
 * three blocks up (the same kinematic jump-and-place the wood task uses) and
 * waits there until health is back to {@code recoverHealth}.</p>
 */
public final class FleeTask implements BotTask {
	private static final double SAFE_DISTANCE = 12.0;
	private static final int CLEAR_TICKS = 100;
	private static final int MAX_TICKS = 20 * 90;
	private static final int PILLAR_BLOCKS = 3;
	/** Filler a player would use to pillar up; cheapest first. */
	private static final List<String> FILLERS = List.of(
		"minecraft:dirt", "minecraft:coarse_dirt", "minecraft:cobblestone",
		"minecraft:gravel", "minecraft:stone", "minecraft:granite");

	private final ReflexConfig cfg;
	private int ticks;
	private int clearTicks;
	private double awayX;
	private double awayZ;
	private boolean done;
	private boolean failed;
	private String result;
	private int pillarHeight;

	public FleeTask(ReflexConfig cfg) {
		this.cfg = cfg;
	}

	@Override
	public void tick(AIBrainPlayer bot) {
		if (done) {
			return;
		}
		ticks++;
		if (ticks > MAX_TICKS) {
			finish(false, "flee timeout");
			return;
		}
		Situation situation = ThreatScanner.scan(bot, cfg);
		Threat nearest = situation.nearestWithin(SAFE_DISTANCE);
		if (nearest == null) {
			clearTicks++;
			if (clearTicks > CLEAR_TICKS) {
				finish(true, pillarHeight > 0 ? "clear from pillar" : "clear");
			}
			return;
		}
		clearTicks = 0;
		if (pillarHeight >= PILLAR_BLOCKS) {
			// On the pillar the mobs cannot follow. Story: eat here and wait
			// until health is back, then hand control back to the task manager.
			if (situation.health() >= cfg.recoverHealth()) {
				finish(true, "recovered on pillar");
			}
			return;
		}
		if (ticks % 10 == 1 || (awayX == 0.0 && awayZ == 0.0)) {
			recomputeAway(bot, situation);
		}
		double[] direction = pickSafe(awayX, awayZ, dir -> groundAhead(bot, dir[0], dir[1]));
		if (direction == null) {
			if (hasFiller(bot)) {
				pillar(bot);
				return;
			}
			// Nothing to place and nowhere to run: at least do not step into
			// the void — hold position and let the attack land.
			return;
		}
		Vec3 target = new Vec3(bot.getX() + direction[0] * 3.0, bot.getY(),
			bot.getZ() + direction[1] * 3.0);
		BotActions.stepToward(bot, target, 0.35);
	}

	private void recomputeAway(AIBrainPlayer bot, Situation situation) {
		double sumX = 0.0;
		double sumZ = 0.0;
		int count = 0;
		for (Threat threat : situation.threats()) {
			if (threat.distance() > 16.0) {
				continue;
			}
			var entity = bot.level().getEntity(threat.entityId());
			if (entity == null) {
				continue;
			}
			sumX += entity.getX() - bot.getX();
			sumZ += entity.getZ() - bot.getZ();
			count++;
		}
		if (count > 0) {
			double length = Math.sqrt(sumX * sumX + sumZ * sumZ);
			awayX = length < 1.0e-4 ? 1.0 : -sumX / length;
			awayZ = length < 1.0e-4 ? 0.0 : -sumZ / length;
		}
	}

	/**
	 * Candidate directions around "away": straight, ±34°, ±69°, ±90°. The first
	 * one whose step is safe wins; {@code null} means the bot is boxed in.
	 * Package-private and pure so the ordering is unit-testable.
	 */
	static double[] pickSafe(double awayX, double awayZ, Predicate<double[]> safe) {
		double length = Math.sqrt(awayX * awayX + awayZ * awayZ);
		double ax = length < 1.0e-6 ? 1.0 : awayX / length;
		double az = length < 1.0e-6 ? 0.0 : awayZ / length;
		for (double angle : new double[] {0.0, 0.6, -0.6, 1.2, -1.2, 1.5708, -1.5708}) {
			double cos = Math.cos(angle);
			double sin = Math.sin(angle);
			double[] dir = {ax * cos - az * sin, ax * sin + az * cos};
			if (safe.test(dir)) {
				return dir;
			}
		}
		return null;
	}

	/** True when a step one, two and three blocks ahead lands on ground ≤ 1 below. */
	private boolean groundAhead(AIBrainPlayer bot, double dx, double dz) {
		for (double distance : new double[] {1.0, 2.0, 3.0}) {
			BlockPos cell = BlockPos.containing(bot.getX() + dx * distance, bot.getY() + 0.1,
				bot.getZ() + dz * distance);
			if (!BotActions.isPassable(bot.level(), cell)
				|| !BotActions.isPassable(bot.level(), cell.above())) {
				return false;
			}
			BlockPos probe = cell;
			int drop = 0;
			while (drop <= 2 && BotActions.isPassable(bot.level(), probe)) {
				probe = probe.below();
				drop++;
			}
			if (drop > 2) {
				return false; // air below: cliff, void or the edge of a platform
			}
		}
		return true;
	}

	/** One pillar block per tick, jump-and-place like a player (see GatherWoodTask). */
	private void pillar(AIBrainPlayer bot) {
		BlockPos feet = bot.blockPosition();
		if (!bot.onGround() && BotActions.isPassable(bot.level(), feet.below())) {
			// Falling and no block under the feet: there is nothing to pillar
			// on. Measured 20:27: knocked off the platform, the bot placed
			// three dirt in mid-air and died from the fall.
			return;
		}
		Item filler = fillerItem(bot);
		if (filler == null || !InventoryTools.select(bot, filler)) {
			return;
		}
		if (!BotActions.isPassable(bot.level(), feet.above(2))) {
			// No headroom left: stop growing (low ceiling) and wait.
			pillarHeight = PILLAR_BLOCKS;
			return;
		}
		double x = bot.getX();
		double z = bot.getZ();
		bot.setPos(x, feet.getY() + 1.05, z);
		bot.setDeltaMovement(Vec3.ZERO);
		boolean invoked = BotActions.placeBlock(bot, feet);
		if (invoked && !bot.level().getBlockState(feet).isAir()) {
			pillarHeight++;
			bot.setPos(x, feet.getY() + 1.0, z);
			bot.setDeltaMovement(Vec3.ZERO);
			bot.setOnGround(true);
			bot.resetFallDistance();
			AIBrainMod.LOGGER.info("FleeTask pillar block {} ({}/{})", feet.toShortString(),
				pillarHeight, PILLAR_BLOCKS);
		} else {
			bot.setPos(x, feet.getY() + 1.0e-3, z);
		}
	}

	private static Item fillerItem(AIBrainPlayer bot) {
		for (String id : FILLERS) {
			Item item = BuiltInRegistries.ITEM.getOptional(Identifier.parse(id)).orElse(null);
			if (item != null && InventoryTools.count(bot, item) > 0) {
				return item;
			}
		}
		return null;
	}

	private static boolean hasFiller(AIBrainPlayer bot) {
		return fillerItem(bot) != null;
	}

	private void finish(boolean ok, String detail) {
		done = true;
		failed = !ok;
		result = "{\"ok\":" + ok + ",\"ticks\":" + ticks + ",\"pillar\":" + pillarHeight
			+ ",\"detail\":\"" + detail.replace("\"", "'") + "\"}";
		AIBrainMod.LOGGER.info("FleeTask {}: {} after {} ticks (pillar {})",
			ok ? "ok" : "failed", detail, ticks, pillarHeight);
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
		return pillarHeight > 0 ? "flee-pillar[" + pillarHeight + "]" : "flee[" + ticks + "]";
	}

	@Override
	public String resultJson() {
		return result;
	}
}
