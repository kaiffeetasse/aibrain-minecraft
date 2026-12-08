package gg.kai.aibrain.reflex;

import net.minecraft.world.phys.Vec3;

import gg.kai.aibrain.AIBrainMod;
import gg.kai.aibrain.bot.AIBrainPlayer;
import gg.kai.aibrain.bot.BotActions;
import gg.kai.aibrain.bot.BotTask;

/**
 * FLEE reflex (TOK-3, first cut): runs straight away from the centre of the
 * threats until no hostile is within 12 blocks for 5 s. The kinematic step is
 * the same one the walk tasks use, so it keeps working in a hole in the ground.
 * Pillar fallback and a full A* retreat are still open (story TOK-3 step 4).
 */
public final class FleeTask implements BotTask {
	private static final double SAFE_DISTANCE = 12.0;
	private static final int CLEAR_TICKS = 100;
	private static final int MAX_TICKS = 20 * 30;

	private final ReflexConfig cfg;
	private int ticks;
	private int clearTicks;
	private double awayX;
	private double awayZ;
	private boolean done;
	private boolean failed;
	private String result;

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
				finish(true, "clear");
			}
			return;
		}
		clearTicks = 0;
		if (ticks % 10 == 1) {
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
		Vec3 target = new Vec3(bot.getX() + awayX * 3.0, bot.getY(), bot.getZ() + awayZ * 3.0);
		BotActions.stepToward(bot, target, 0.35);
	}

	private void finish(boolean ok, String detail) {
		done = true;
		failed = !ok;
		result = "{\"ok\":" + ok + ",\"ticks\":" + ticks + ",\"detail\":\"" + detail.replace("\"", "'") + "\"}";
		AIBrainMod.LOGGER.info("FleeTask {}: {} after {} ticks", ok ? "ok" : "failed", detail, ticks);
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
		return "flee[" + ticks + "]";
	}

	@Override
	public String resultJson() {
		return result;
	}
}
