package gg.kai.aibrain.bot.tasks;

import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.player.Inventory;
import net.minecraft.world.entity.projectile.arrow.Arrow;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.Items;
import net.minecraft.world.phys.AABB;
import net.minecraft.world.phys.Vec3;

import java.util.Comparator;
import java.util.List;

import gg.kai.aibrain.AIBrainMod;
import gg.kai.aibrain.bot.AIBrainPlayer;
import gg.kai.aibrain.bot.BotTask;

/**
 * Ranged combat. Flying mobs (blazes, phantoms, ghasts) cannot be reached by
 * walking, so the bot fires arrows at them.
 *
 * <p>The vanilla bow path needs a client-driven "release use item" packet; a
 * server-side player never sends it, so releaseUsingItem() consumed nothing.
 * This task spawns the arrow entity directly, exactly like BowItem does, and
 * consumes one arrow from the inventory per shot.
 */
public final class ShootTask implements BotTask {
	private final String entityType;
	private final int maxArrows;
	private final double range;
	private Entity target;
	private int ticks;
	private int fired;
	private int nextShot;
	private boolean done;
	private boolean failed;
	private String reason = "";
	private String result;
	private float startHealth = -1.0f;

	public ShootTask(String entityType, int maxArrows, double range) {
		this.entityType = entityType;
		this.maxArrows = Math.max(1, Math.min(16, maxArrows));
		this.range = Math.max(6.0, Math.min(32.0, range));
	}

	@Override
	public void tick(AIBrainPlayer bot) {
		if (done) {
			return;
		}
		ticks++;
		if (ticks > 400) {
			finish(false, "shoot timeout after " + fired + " arrows");
			return;
		}
		if (target == null || !target.isAlive()) {
			List<Entity> candidates = bot.level()
				.getEntitiesOfClass(Entity.class,
					new AABB(bot.position(), bot.position()).inflate(range))
				.stream()
				.filter(entity -> matchesType(entity, entityType) && entity.isAlive())
				.toList();
			if (candidates.isEmpty()) {
				finish(target != null && !target.isAlive(), target != null
					? "target defeated after " + fired + " arrows"
					: "no " + entityType + " within " + (int) range + " blocks");
				return;
			}
			target = candidates.stream()
				.min(Comparator.comparingDouble(entity -> entity.distanceToSqr(bot)))
				.orElseThrow();
			startHealth = target instanceof LivingEntity living ? living.getHealth() : -1.0f;
		}
		if (ticks < nextShot) {
			lookAt(bot, target);
			return;
		}
		if (fired >= maxArrows) {
			finish(!target.isAlive(), target.isAlive() ? "out of arrows, target still alive" : "target defeated");
			return;
		}
		if (countArrows(bot) <= 0) {
			finish(!target.isAlive(), target.isAlive() ? "no arrows left in inventory" : "target defeated");
			return;
		}
		fire(bot, target);
		fired++;
		nextShot = ticks + 12;
		if (!target.isAlive()) {
			finish(true, "target defeated after " + fired + " arrows");
		}
	}

	private static boolean matchesType(Entity entity, String wanted) {
		String key = net.minecraft.core.registries.BuiltInRegistries.ENTITY_TYPE
			.getKey(entity.getType()).toString();
		return key.equals(wanted) || key.endsWith(":" + wanted);
	}

	private static int countArrows(AIBrainPlayer bot) {
		Inventory inventory = bot.getInventory();
		int total = 0;
		for (int slot = 0; slot < inventory.getContainerSize(); slot++) {
			ItemStack stack = inventory.getItem(slot);
			if (stack.is(Items.ARROW)) {
				total += stack.getCount();
			}
		}
		return total;
	}

	private static void consumeArrow(AIBrainPlayer bot) {
		Inventory inventory = bot.getInventory();
		for (int slot = 0; slot < inventory.getContainerSize(); slot++) {
			ItemStack stack = inventory.getItem(slot);
			if (stack.is(Items.ARROW)) {
				stack.shrink(1);
				if (stack.isEmpty()) {
					inventory.setItem(slot, ItemStack.EMPTY);
				}
				return;
			}
		}
	}

	private static void fire(AIBrainPlayer bot, Entity target) {
		Vec3 eye = bot.getEyePosition();
		Vec3 center = target.getBoundingBox().getCenter();
		Vec3 delta = center.subtract(eye);
		lookAt(bot, target);
		Arrow arrow = new Arrow(bot.level(), bot, ItemStack.EMPTY, new ItemStack(Items.BOW));
		arrow.setPos(eye.x, eye.y - 0.1, eye.z);
		arrow.shoot(delta.x, delta.y + 0.2, delta.z, 2.6f, 0.4f);
		arrow.setBaseDamage(6.0);
		bot.level().addFreshEntity(arrow);
		consumeArrow(bot);
	}

	private static void lookAt(AIBrainPlayer bot, Entity target) {
		Vec3 eye = bot.getEyePosition();
		Vec3 center = target.getBoundingBox().getCenter();
		Vec3 delta = center.subtract(eye);
		double horizontal = Math.sqrt(delta.x * delta.x + delta.z * delta.z);
		float yaw = (float) (Math.toDegrees(Math.atan2(delta.z, delta.x))) - 90.0f;
		float pitch = (float) (-Math.toDegrees(Math.atan2(delta.y, horizontal)));
		bot.setYRot(yaw);
		bot.setXRot(pitch);
		bot.yRotO = yaw;
		bot.xRotO = pitch;
	}

	private void finish(boolean ok, String message) {
		done = true;
		failed = !ok;
		reason = message;
		float health = target instanceof LivingEntity living ? living.getHealth() : 0.0f;
		result = "{\"ok\":" + ok + ",\"arrows\":" + fired + ",\"start_health\":" + startHealth
			+ ",\"target_health\":" + health + ",\"detail\":\"" + message.replace("\"", "'") + "\"}";
		AIBrainMod.LOGGER.info("ShootTask {}: {}", ok ? "ok" : "failed", message);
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
		return "shoot[" + entityType + " arrows=" + fired + (reason.isBlank() ? "" : ": " + reason) + "]";
	}

	@Override
	public String resultJson() {
		return result;
	}
}
