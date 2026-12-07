package gg.kai.aibrain.bot.tasks;

import net.minecraft.core.BlockPos;
import net.minecraft.world.InteractionHand;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.monster.Enemy;
import net.minecraft.world.phys.Vec3;

import java.util.List;

import gg.kai.aibrain.AIBrainMod;
import gg.kai.aibrain.bot.AIBrainPlayer;
import gg.kai.aibrain.bot.BlockBreaker;
import gg.kai.aibrain.bot.BotActions;
import gg.kai.aibrain.bot.BotTask;
import gg.kai.aibrain.bot.Navigator;

/**
 * Melee combat: finds a target, closes in and hits on the vanilla attack
 * cooldown. Damage goes through {@link AIBrainPlayer#attack(Entity)}, so
 * knockback, criticals, enchantments and durability are the real ones.
 *
 * <p>Closing in uses the A* navigator, not bare horizontal steps: a wounded
 * mob that drops off a ledge is only reachable downwards. Measured
 * 2026-12-06 18:33 — a skeleton at 101.9 129 -31.6 stood five blocks below
 * the bot, which then pushed against the ledge for 122 s without a single log
 * line; the tool call timed out and the mob survived at 1.5 HP.</p>
 *
 * <p>Every approach is bounded: no hit for {@link #NO_HIT_LIMIT} ticks, a
 * target beyond {@link #CHASE_RADIUS}, no path, or no movement ends the task
 * with {@code ok:false} and a reason, so the agent can decide instead of
 * waiting out its own timeout.</p>
 */
public final class AttackTask implements BotTask {
	private static final double ATTACK_RANGE = 3.0;
	private static final double CHASE_RADIUS = 24.0;
	private static final int NO_HIT_LIMIT = 200;   // 10 s
	private static final int STUCK_LIMIT = 60;     // 3 s without moving 0.3 blocks

	private final String typeId;
	private final boolean hostileOnly;
	private final int wantedKills;
	private int kills;
	private int hits;
	private float attackScale;
	private float healthBefore;
	private int ticks;
	private int ticksSinceHit;
	private int ticksSincePath;
	private int stuckTicks;
	private int planFailures;
	private double lastX;
	private double lastY;
	private double lastZ;
	private Entity target;
	private net.minecraft.world.item.ItemStack equippedWeapon;
	private List<Vec3> path;
	private int waypoint;
	private BlockPos pathGoal;
	private boolean done;
	private boolean failed;
	private String reason = "";
	private String result;

	public AttackTask(String typeId, boolean hostileOnly, int wantedKills) {
		this.typeId = typeId == null ? "" : typeId;
		this.hostileOnly = hostileOnly;
		this.wantedKills = Math.max(1, wantedKills);
	}

	@Override
	public void tick(AIBrainPlayer bot) {
		if (done) {
			return;
		}
		ticks++;
		ticksSinceHit++;
		if (ticks > 20 * 60 * 5) {
			fail("combat timeout, " + kills + "/" + wantedKills + " defeated");
			return;
		}
		if (target == null || !target.isAlive()) {
			if (target != null) {
				// The mob vanished: with melee only our hits can have done it.
				kills++;
				target = null;
				path = null;
			}
			if (kills >= wantedKills) {
				finish(true, "defeated " + kills + " target(s)");
				return;
			}
			target = findTarget(bot);
			if (target == null) {
				finish(kills > 0, kills > 0 ? "no further targets" : "no target within 24 blocks");
				return;
			}
			AIBrainMod.LOGGER.info("AttackTask target {} at {} ({} blocks away)",
				net.minecraft.core.registries.BuiltInRegistries.ENTITY_TYPE.getKey(target.getType()),
				target.blockPosition().toShortString(), String.format("%.1f", bot.distanceTo(target)));
			resetTracking(bot);
			equipWeapon(bot);
		}

		double distance = bot.distanceTo(target);
		if (distance > CHASE_RADIUS) {
			fail("target left the chase radius: " + String.format("%.1f", distance)
				+ " blocks away at " + target.blockPosition().toShortString()
				+ " after " + hits + " hit(s)");
			return;
		}
		if (ticksSinceHit > NO_HIT_LIMIT) {
			fail("no hit in " + NO_HIT_LIMIT + " ticks; target at " + target.blockPosition().toShortString()
				+ " (" + String.format("%.1f", distance) + " blocks away, bot at "
				+ bot.blockPosition().toShortString() + ")");
			return;
		}
		if (distance > ATTACK_RANGE) {
			approach(bot);
			return;
		}

		BotActions.lookAt(bot, target.position().add(0.0, target.getBbHeight() * 0.5, 0.0));
		// Wait for the vanilla attack charge instead of resetting it: a reset
		// every tick kept the strength scale at ~0.1, so every hit did 19 % of
		// its nominal damage (measured 2026-12-06: 0.19 instead of 1.0).
		if (bot.getAttackStrengthScale(0.5f) < 0.9f) {
			if (ticks % 20 == 0) {
				AIBrainMod.LOGGER.info("AttackTask waiting: scale={} delay={}", String.format("%.2f", bot.getAttackStrengthScale(0.5f)),
					String.format("%.1f", bot.getCurrentItemAttackStrengthDelay()));
			}
			return;
		}
		if (bot.getMainHandItem() != equippedWeapon) {
			equipWeapon(bot);
		}
		attackScale = bot.getAttackStrengthScale(0.5f);
		healthBefore = target instanceof LivingEntity living ? living.getHealth() : 0.0f;
		bot.attack(target);
		bot.swing(InteractionHand.MAIN_HAND, net.minecraft.world.item.component.SwingAnimation.DEFAULT, true);
		if (target instanceof LivingEntity living) {
			AIBrainMod.LOGGER.info("AttackTask hit {}: scale={} hp {} -> {} (dmg {})",
				net.minecraft.core.registries.BuiltInRegistries.ENTITY_TYPE.getKey(target.getType()),
				String.format("%.2f", attackScale), String.format("%.1f", healthBefore),
				String.format("%.1f", living.getHealth()), String.format("%.2f", healthBefore - living.getHealth()));
		}
		hits++;
		ticksSinceHit = 0;
	}

	/** Holds the strongest melee weapon; mining may have left a tool, dirt or a bare hand selected. */
	private void equipWeapon(AIBrainPlayer bot) {
		BlockBreaker.equipBestWeapon(bot);
		equippedWeapon = bot.getMainHandItem();
	}

	/** Walks to the target with A*, replanning while the mob moves. */
	private void approach(AIBrainPlayer bot) {
		BlockPos goal = target.blockPosition();
		boolean needsPlan = path == null || waypoint >= path.size()
			|| ticks - ticksSincePath > 100
			|| pathGoal == null || !pathGoal.equals(goal);
		if (needsPlan) {
			path = Navigator.findPath(bot.level(), bot.blockPosition(), goal);
			ticksSincePath = ticks;
			pathGoal = goal;
			waypoint = 0;
			if (path == null) {
				planFailures++;
				if (planFailures >= 3) {
					fail("no path from " + bot.blockPosition().toShortString() + " to target at "
						+ goal.toShortString() + " (3 attempts): " + Navigator.lastFailure());
				}
				return;
			}
			planFailures = 0;
		}
		while (waypoint < path.size() && bot.position().distanceTo(path.get(waypoint)) < 1.2) {
			waypoint++;
		}
		if (waypoint >= path.size()) {
			// Reached the cell the path was planned for; the mob moved on.
			path = null;
			return;
		}
		if (ticks == 1 || ticks % 40 == 0) {
			lastX = bot.getX();
			lastY = bot.getY();
			lastZ = bot.getZ();
			stuckTicks = 0;
		}
		double moved = Math.abs(bot.getX() - lastX) + Math.abs(bot.getY() - lastY) + Math.abs(bot.getZ() - lastZ);
		if (moved < 0.3) {
			stuckTicks++;
		} else {
			stuckTicks = 0;
		}
		if (stuckTicks > STUCK_LIMIT) {
			fail("stuck at " + bot.blockPosition().toShortString() + " while chasing target at "
				+ goal.toShortString());
			return;
		}
		BotActions.stepToward(bot, path.get(waypoint), 0.3);
	}

	private void resetTracking(AIBrainPlayer bot) {
		ticksSinceHit = 0;
		ticksSincePath = Integer.MIN_VALUE / 2;
		stuckTicks = 0;
		path = null;
		waypoint = 0;
		pathGoal = null;
		lastX = bot.getX();
		lastY = bot.getY();
		lastZ = bot.getZ();
	}

	private Entity findTarget(AIBrainPlayer bot) {
		List<Entity> candidates = bot.level().getEntities(bot, bot.getBoundingBox().inflate(24.0),
			entity -> entity instanceof LivingEntity living && living.isAlive()
				&& (typeId.isEmpty() || net.minecraft.core.registries.BuiltInRegistries.ENTITY_TYPE
					.getKey(entity.getType()).toString().equals(typeId))
				&& (!hostileOnly || entity instanceof Enemy));
		Entity best = null;
		double bestDistance = Double.MAX_VALUE;
		for (Entity candidate : candidates) {
			double distance = candidate.distanceTo(bot);
			if (distance < bestDistance) {
				bestDistance = distance;
				best = candidate;
			}
		}
		return best;
	}

	private void finish(boolean ok, String message) {
		done = true;
		failed = !ok;
		reason = message;
		result = "{\"ok\":" + ok + ",\"kills\":" + kills + ",\"wanted\":" + wantedKills
			+ ",\"hits\":" + hits
			+ ",\"target\":\"" + typeId + "\",\"detail\":\"" + message.replace("\"", "'") + "\"}";
		AIBrainMod.LOGGER.info("AttackTask {}: {}", ok ? "ok" : "failed", message);
	}

	private void fail(String why) {
		finish(false, why);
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
		return "attack[" + (typeId.isBlank() ? "hostiles" : typeId) + " " + kills + "/" + wantedKills
			+ (reason.isBlank() ? "" : ": " + reason) + "]";
	}

	@Override
	public String resultJson() {
		return result;
	}
}
