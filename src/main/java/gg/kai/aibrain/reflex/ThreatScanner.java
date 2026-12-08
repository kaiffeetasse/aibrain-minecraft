package gg.kai.aibrain.reflex;

import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.tags.ItemTags;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.monster.Creeper;
import net.minecraft.world.entity.monster.Enemy;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.Items;

import java.util.ArrayList;
import java.util.List;
import java.util.Optional;
import java.util.UUID;

import gg.kai.aibrain.bot.AIBrainPlayer;

/**
 * Reads the world around the bot into a {@link Situation} (TOK-3). The only
 * state it keeps is the health delta of the last scan, which is how a silent
 * hit from behind becomes {@code tookDamageRecently} without the LLM noticing.
 */
public final class ThreatScanner {
	/** How long a health drop counts as a recent attack. */
	private static final long DAMAGE_MEMORY_TICKS = 60;
	private static UUID lastBot;
	private static float lastHealth = -1.0f;
	private static long damagedUntil = Long.MIN_VALUE;

	private ThreatScanner() {
	}

	public static Situation scan(AIBrainPlayer bot, ReflexConfig cfg) {
		long now = bot.level().getGameTime();
		float health = bot.getHealth();
		if (!bot.getUUID().equals(lastBot)) {
			lastBot = bot.getUUID();
			lastHealth = health;
			damagedUntil = Long.MIN_VALUE;
		}
		if (health < lastHealth) {
			damagedUntil = now + DAMAGE_MEMORY_TICKS;
		}
		lastHealth = health;

		List<Threat> threats = new ArrayList<>();
		double radius = cfg.scanRadius();
		for (Entity entity : bot.level().getEntities(bot, bot.getBoundingBox().inflate(radius),
			entity -> entity instanceof Enemy && entity.isAlive())) {
			double distance = Math.sqrt(bot.distanceToSqr(entity));
			if (distance > radius) {
				continue;
			}
			String type = BuiltInRegistries.ENTITY_TYPE.getKey(entity.getType()).toString();
			if (cfg.neutral().contains(type)) {
				continue;
			}
			boolean ranged = isRanged(type);
			boolean exploding = entity instanceof Creeper creeper && creeper.getSwellDir() > 0;
			float targetHealth = entity instanceof LivingEntity living ? living.getHealth() : 0.0f;
			threats.add(new Threat(type, entity.getId(), distance, ranged, exploding,
				safeLineOfSight(bot, entity), targetHealth));
		}

		Optional<String> attacker = bot.getLastHurtByMob() == null
			? Optional.empty()
			: Optional.of(BuiltInRegistries.ENTITY_TYPE.getKey(bot.getLastHurtByMob().getType()).toString());

		return new Situation(health, bot.getFoodData().getFoodLevel(), bot.getFoodData().getSaturationLevel(),
			bot.getAirSupply(), bot.isOnFire(), bot.isInLava(), now <= damagedUntil, attacker,
			threats, hasMeleeWeapon(bot), hasBow(bot), count(bot, Items.ARROW),
			hasFood(bot), hasFiller(bot), now);
	}

	/** Shooters keep their distance; a 26.3 class reorganisation must not hide them. */
	private static boolean isRanged(String type) {
		return type.endsWith("skeleton") || type.endsWith("stray") || type.endsWith("bogged")
			|| type.endsWith("witch") || type.endsWith("blaze") || type.endsWith("pillager")
			|| type.endsWith("illusioner") || type.endsWith("shulker");
	}

	/** Line of sight is a nice-to-have; an API change must not crash the reflex layer. */
	private static boolean safeLineOfSight(AIBrainPlayer bot, Entity entity) {
		try {
			return bot.hasLineOfSight(entity);
		} catch (RuntimeException exception) {
			return false;
		}
	}

	private static boolean hasMeleeWeapon(AIBrainPlayer bot) {
		for (ItemStack stack : stacks(bot)) {
			if (stack.is(ItemTags.SWORDS)) {
				return true;
			}
		}
		return false;
	}

	private static boolean hasBow(AIBrainPlayer bot) {
		for (ItemStack stack : stacks(bot)) {
			if (stack.is(Items.BOW)) {
				return true;
			}
		}
		return false;
	}

	private static boolean hasFood(AIBrainPlayer bot) {
		for (ItemStack stack : stacks(bot)) {
			if (stack.has(net.minecraft.core.component.DataComponents.FOOD)) {
				return true;
			}
		}
		return false;
	}

	private static boolean hasFiller(AIBrainPlayer bot) {
		for (ItemStack stack : stacks(bot)) {
			if (stack.is(Items.DIRT) || stack.is(Items.COARSE_DIRT) || stack.is(Items.GRAVEL)
				|| stack.is(Items.COBBLESTONE) || stack.is(Items.STONE) || stack.is(Items.GRANITE)) {
				return true;
			}
		}
		return false;
	}

	private static int count(AIBrainPlayer bot, net.minecraft.world.item.Item item) {
		int total = 0;
		for (ItemStack stack : stacks(bot)) {
			if (stack.is(item)) {
				total += stack.getCount();
			}
		}
		return total;
	}

	private static List<ItemStack> stacks(AIBrainPlayer bot) {
		List<ItemStack> stacks = new ArrayList<>();
		for (int slot = 0; slot < bot.getInventory().getContainerSize(); slot++) {
			ItemStack stack = bot.getInventory().getItem(slot);
			if (!stack.isEmpty()) {
				stacks.add(stack);
			}
		}
		return stacks;
	}
}