package gg.kai.aibrain.bot.tasks;

import net.minecraft.world.InteractionHand;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.monster.Enemy;
import net.minecraft.world.phys.Vec3;

import java.util.List;

import gg.kai.aibrain.AIBrainMod;
import gg.kai.aibrain.bot.AIBrainPlayer;
import gg.kai.aibrain.bot.BotActions;
import gg.kai.aibrain.bot.BotTask;

/**
 * Melee combat: finds a target, walks into reach and hits on the vanilla
 * attack cooldown. Damage goes through {@link AIBrainPlayer#attack(Entity)}, so
 * knockback, criticals, enchantments and durability are the real ones.
 */
public final class AttackTask implements BotTask {
	private final String typeId;
	private final boolean hostileOnly;
	private final int wantedKills;
	private int kills;
	private int hits;
	private float attackScale;
	private float healthBefore;
	private int ticks;
	private Entity target;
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
		if (ticks > 20 * 60 * 5) {
			fail("combat timeout, " + kills + "/" + wantedKills + " defeated");
			return;
		}
		if (target == null || !target.isAlive()) {
			if (target != null) {
				kills++;
				target = null;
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
		}

		double distance = bot.distanceTo(target);
		if (distance > 3.0) {
			BotActions.stepToward(bot, target.position(), 0.3);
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
