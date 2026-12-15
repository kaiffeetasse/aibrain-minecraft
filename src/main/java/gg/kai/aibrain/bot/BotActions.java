package gg.kai.aibrain.bot;

import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.network.protocol.game.ServerboundPlayerActionPacket;
import net.minecraft.world.InteractionHand;
import net.minecraft.world.entity.item.ItemEntity;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.levelgen.Heightmap;
import net.minecraft.world.phys.BlockHitResult;
import net.minecraft.world.phys.Vec3;

import java.util.List;
import java.util.OptionalDouble;
import java.util.function.DoublePredicate;

/**
 * Deterministic, server-side actions for the virtual player. The LLM never
 * edits movement or world state directly; it only chooses these primitives.
 */
public final class BotActions {
	private BotActions() {
	}

	public static void lookAt(AIBrainPlayer bot, Vec3 target) {
		Vec3 eye = bot.getEyePosition();
		double dx = target.x - eye.x;
		double dy = target.y - eye.y;
		double dz = target.z - eye.z;
		double horizontal = Math.sqrt(dx * dx + dz * dz);
		float yaw = (float) (Math.toDegrees(Math.atan2(dz, dx)) - 90.0);
		float pitch = (float) (-Math.toDegrees(Math.atan2(dy, horizontal)));
		bot.setYRot(yaw);
		bot.setXRot(pitch);
		bot.setYHeadRot(yaw);
	}

	/** Moves one step toward a target. Returns true when within reach. */
	public static boolean moveStep(AIBrainPlayer bot, Vec3 target, double speed) {
		return stepToward(bot, target, speed);
	}

	/**
	 * One movement tick toward a target. A diagonal step that a wall corner
	 * blocks would otherwise turn into a jitter loop: the body advances 0.28
	 * into the corner, the collision check centres it back onto the cell
	 * centre, and the next tick repeats that forever (measured 2026-12-07
	 * 04:05 — 480 ticks without progress toward a waypoint 1.5 blocks away).
	 * When the direct step is refused without any movement, slide along the
	 * free axis like a player walking around the corner.
	 */
	public static boolean stepToward(AIBrainPlayer bot, Vec3 target, double speed) {
		Vec3 before = bot.position();
		if (stepStraight(bot, target, speed)) {
			return true;
		}
		if (bot.position().distanceToSqr(before) > 1.0e-6) {
			return false;
		}
		slideAlongWall(bot, target, speed);
		return false;
	}

	/** The direct step: walk, step up one block, drop from ledges. */
	private static boolean stepStraight(AIBrainPlayer bot, Vec3 target, double speed) {
		Level level = bot.level();
		Vec3 current = bot.position();
		double dx = target.x - current.x;
		double dz = target.z - current.z;
		double distance = Math.sqrt(dx * dx + dz * dz);
		if (distance <= 0.25) {
			// A target one block above or below with no horizontal offset is
			// a STEP, not an arrival. The old `|dy| <= 1.0` shortcut returned
			// true without moving, so WalkTask burned the waypoint and finally
			// reported arrival one block below the goal (measured 2026-12-07
			// 06:23:53: "arrived" at 119,133,-10 for goal 118,134,-10) and
			// hung in front of every one-block step (06:37:40: 81 ticks stuck
			// at 124,136,-18, next waypoint 124.5,137.0,-17.5, body at
			// 124.5,136.0,-17.5 — zero movement, three re-plans, same result).
			// Only the same feet level is done; anything else climbs or drops.
			if (Math.abs(target.y - current.y) <= 1.0e-3) {
				return true;
			}
			return climbVertically(bot, level, current, target.y);
		}
		lookAt(bot, target);
		double step = Math.min(speed, Math.max(distance, 1.0e-4));
		double ux = distance > 1.0e-6 ? dx / distance : 0.0;
		double uz = distance > 1.0e-6 ? dz / distance : 0.0;
		double nextX = current.x + ux * step;
		double nextZ = current.z + uz * step;
		double nextY = current.y;
		boolean cellAdjusted = false;

		BlockPos feet = BlockPos.containing(nextX, nextY + 0.1, nextZ);
		BlockPos head = feet.above();
		if (!isPassable(level, feet) || !isPassable(level, head)) {
			BlockPos stepUp = feet.above();
			if (isPassable(level, stepUp) && isPassable(level, stepUp.above())) {
				nextY += 1.0;
				cellAdjusted = true;
			} else {
				return false;
			}
		} else if (isPassable(level, feet.below())) {
			// No ground under the next position: drop, but land on the first
			// solid block instead of sinking into it.
			double dy = target.y - current.y;
			if (bot.isInWater() && dy >= 0.0) {
				// F-186: swimming at depth or rising must not sink. The old
				// forced 0.5 drop below made every upward water path diverge
				// within ticks (live t264: "body 2.0 blocks below waypoint"
				// while stepToward sank the bot away from its target).
				nextY = current.y + Math.min(0.5, dy);
			} else {
				double descend = Math.min(0.5, Math.max(0.0, -dy));
				if (descend <= 0.0) {
					descend = 0.5;
				}
				nextY = current.y - descend;
			}
			cellAdjusted = true;
			BlockPos landing = BlockPos.containing(nextX, nextY + 0.1, nextZ);
			if (!isPassable(level, landing)) {
				nextY = landing.getY() + 1.0;
			}
		}

		// The hitbox (0.6 wide) reaches a step block 0.3 before the centre
		// does, so the cell logic above still sees level ground. Step up here
		// when the planner wants to go up, instead of falling into the
		// centring fallback, which lands on the same blocked position. Only
		// from an unadjusted level: after a cell step-up or drop, another +1
		// would double-step or leave the bot floating half a block.
		final double fitX = nextX;
		final double fitZ = nextZ;
		OptionalDouble resolvedY = cellAdjusted
				? OptionalDouble.empty()
				: resolveStepY(nextY, target.y, y -> fits(bot, fitX, y, fitZ));
		if (resolvedY.isPresent()) {
			nextY = resolvedY.getAsDouble();
		} else if (!fits(bot, nextX, nextY, nextZ)) {
			// The 0.6-wide body hits the next column 0.3 blocks before its
			// centre enters it, so the centre-cell test above never sees a
			// one-block step. Measured 2026-12-07 02:24: the body stopped
			// 0.3 blocks short of 113,133 (centre still in 112,133, box
			// already in 113,133), was centred back and every walk over a
			// step failed with "stuck". Lift onto the step instead: the
			// cell 0.35 ahead at feet level must be solid, the two cells
			// above it free.
			if (!cellAdjusted) {
				BlockPos ahead = BlockPos.containing(nextX + ux * 0.35, nextY + 0.1, nextZ + uz * 0.35);
				if (!isPassable(level, ahead)
					&& isPassable(level, ahead.above()) && isPassable(level, ahead.above(2))) {
					nextY += 1.0;
				}
			}
		}
		if (!fits(bot, nextX, nextY, nextZ)) {
			// The step is kinematically applied, so nothing keeps the 0.6-wide
			// box inside one cell. Off-centre in a 1x1 shaft it overlaps the
			// wall and vanilla suffocates the bot inside a cell that reads as
			// air (measured 2026-12-06 15:34: x=92.2 -> 20 HP to 0 in 12 s).
			// Centre on the destination cell, otherwise refuse the step.
			Vec3 centred = centreInCell(nextX, nextY, nextZ);
			if (!fits(bot, centred.x, centred.y, centred.z)) {
				return false;
			}
			// Centring is only a safety net against a body that overlaps a wall.
			// If it would carry the bot away from the goal, refuse the step
			// instead: that backwards nudge is what produced the corner jitter.
			double beforeGap = Math.hypot(target.x - current.x, target.z - current.z);
			double afterGap = Math.hypot(target.x - centred.x, target.z - centred.z);
			if (afterGap > beforeGap + 1.0e-9) {
				return false;
			}
			nextX = centred.x;
			nextZ = centred.z;
		}

		bot.setPos(nextX, nextY, nextZ);
		bot.setDeltaMovement(0.0, 0.0, 0.0);
		bot.setOnGround(true);
		bot.resetFallDistance();
		return false;
	}

	/**
	 * Picks the Y for a step: the current level when the hitbox fits there,
	 * one block up when it does not and the target lies above, else empty.
	 */
	static OptionalDouble resolveStepY(double currentY, double targetY, DoublePredicate fitsAtY) {
		if (fitsAtY.test(currentY)) {
			return OptionalDouble.of(currentY);
		}
		if (targetY > currentY + 0.5 && fitsAtY.test(currentY + 1.0)) {
			return OptionalDouble.of(currentY + 1.0);
		}
		return OptionalDouble.empty();
	}

	/**
	 * Moves along the axis with more remaining distance, else along the other
	 * one. Only used when the direct step was refused; it either makes progress
	 * around the obstacle or leaves the body where it is.
	 */
	private static void slideAlongWall(AIBrainPlayer bot, Vec3 target, double speed) {
		Vec3 current = bot.position();
		double dx = target.x - current.x;
		double dz = target.z - current.z;
		boolean xFirst = Math.abs(dx) > Math.abs(dz);
		double[][] axes = xFirst
			? new double[][]{{Math.signum(dx), 0.0}, {0.0, Math.signum(dz)}}
			: new double[][]{{0.0, Math.signum(dz)}, {Math.signum(dx), 0.0}};
		for (double[] axis : axes) {
			if (axis[0] == 0.0 && axis[1] == 0.0) {
				continue;
			}
			Vec3 was = bot.position();
			Vec3 axisTarget = new Vec3(was.x + axis[0] * speed, was.y, was.z + axis[1] * speed);
			stepStraight(bot, axisTarget, speed);
			if (bot.position().distanceToSqr(was) > 1.0e-6) {
				return;
			}
		}
	}

	/** True when the player's real hitbox has no collision at this position. */
	public static boolean fits(AIBrainPlayer bot, double x, double y, double z) {
		var box = bot.getBoundingBox().move(x - bot.getX(), y - bot.getY(), z - bot.getZ());
		return bot.level().noCollision(bot, box.deflate(1.0e-3));
	}

	public static Vec3 centreInCell(double x, double y, double z) {
		return new Vec3(Math.floor(x) + 0.5, y, Math.floor(z) + 0.5);
	}

	/**
	 * Climbs or drops one block when the target lies straight above or below.
	 *
	 * <p>A purely vertical target gives a zero-length horizontal step, so the
	 * normal walk code would never move. Treating it as a one-block jump keeps
	 * the bot able to leave a shaft instead of reporting arrival from inside.</p>
	 */
	private static boolean climbVertically(AIBrainPlayer bot, Level level, Vec3 current, double targetY) {
		double dy = targetY - current.y;
		double nextY = current.y + Math.signum(dy) * Math.min(1.0, Math.abs(dy));
		BlockPos feet = BlockPos.containing(current.x, nextY + 0.1, current.z);
		BlockPos head = feet.above();
		if (!isPassable(level, feet) || !isPassable(level, head)) {
			return false;
		}
		if (!fits(bot, current.x, nextY, current.z)) {
			Vec3 centred = centreInCell(current.x, nextY, current.z);
			if (!fits(bot, centred.x, centred.y, centred.z)) {
				return false;
			}
			bot.setPos(centred.x, centred.y, centred.z);
			bot.setDeltaMovement(0.0, 0.0, 0.0);
			bot.setOnGround(true);
			bot.resetFallDistance();
			return false;
		}
		bot.setPos(current.x, nextY, current.z);
		bot.setDeltaMovement(0.0, 0.0, 0.0);
		bot.setOnGround(true);
		bot.resetFallDistance();
		return false;
	}

	public static boolean isPassable(Level level, BlockPos pos) {
		BlockState state = level.getBlockState(pos);
		return state.getCollisionShape(level, pos).isEmpty();
	}

	public static void startMining(AIBrainPlayer bot, BlockPos pos) {
		lookAt(bot, Vec3.atCenterOf(pos));
		int maxY = bot.level().getHeight(Heightmap.Types.WORLD_SURFACE, pos.getX(), pos.getZ());
		gg.kai.aibrain.AIBrainMod.LOGGER.info(
			"startMining pos={} dist={} inRange={} mayInteract={} restricted={} hand={} state={}",
			pos,
			Math.sqrt(bot.getEyePosition().distanceToSqr(Vec3.atCenterOf(pos))),
			bot.isWithinBlockInteractionRange(pos, 1.0),
			bot.level().mayInteract(bot, pos),
			bot.blockActionRestricted(bot.level(), pos, bot.gameMode.getGameModeForPlayer()),
			bot.getMainHandItem(),
			bot.level().getBlockState(pos)
		);
		bot.gameMode.handleBlockBreakAction(pos, ServerboundPlayerActionPacket.Action.START_DESTROY_BLOCK,
			Direction.UP, Math.max(maxY, pos.getY() + 1), 0);
	}

	public static void stopMining(AIBrainPlayer bot, BlockPos pos) {
		bot.gameMode.handleBlockBreakAction(pos, ServerboundPlayerActionPacket.Action.ABORT_DESTROY_BLOCK,
			Direction.UP, pos.getY() + 1, 0);
	}

	public static int findItemSlot(AIBrainPlayer bot, Item item) {
		for (int slot = 0; slot < bot.getInventory().getContainerSize(); slot++) {
			ItemStack stack = bot.getInventory().getItem(slot);
			if (!stack.isEmpty() && stack.is(item)) {
				return slot;
			}
		}
		return -1;
	}

	public static int countItem(AIBrainPlayer bot, Item item) {
		int count = 0;
		for (int slot = 0; slot < bot.getInventory().getContainerSize(); slot++) {
			ItemStack stack = bot.getInventory().getItem(slot);
			if (!stack.isEmpty() && stack.is(item)) {
				count += stack.getCount();
			}
		}
		return count;
	}

	/** Places the currently selected item against the block below target. */
	public static boolean placeBlock(AIBrainPlayer bot, BlockPos target) {
		BlockPos support = target.below();
		Level level = bot.level();
		if (!isPassable(level, target)) {
			return false;
		}
		ItemStack stack = bot.getInventory().getSelectedItem();
		if (stack.isEmpty()) {
			return false;
		}
		lookAt(bot, Vec3.atCenterOf(target));
		Vec3 hit = Vec3.atCenterOf(support).add(0.0, 0.5, 0.0);
		BlockHitResult result = new BlockHitResult(hit, Direction.UP, support, false);
		bot.gameMode.useItemOn(bot, level, stack, InteractionHand.MAIN_HAND, result);
		if (!isPassable(level, target)) {
			// The guard must not treat the bot's own furnace/chest as "someone
			// else's build" — without this the bot places a furnace and can
			// never open it again (measured 2026-12-10 20:31, charcoal-torch).
			gg.kai.aibrain.guard.Guard.noteOwnPlace(level, target);
		}
		return true;
	}

	public static void pickupNearbyItems(AIBrainPlayer bot, double radius) {
		List<ItemEntity> items = bot.level().getEntitiesOfClass(ItemEntity.class, bot.getBoundingBox().inflate(radius));
		for (ItemEntity item : items) {
			if (item.isAlive()) {
				int before = countAllItems(bot);
				item.playerTouch(bot);
				int after = countAllItems(bot);
				if (after == before) {
					// Only the failure is worth a log line: a full inventory
					// used to look like a successful pickup for hours.
					gg.kai.aibrain.AIBrainMod.LOGGER.info(
						"pickupNearbyItems refused {} x{} at dist={} (main slots {}/{}): nothing entered the inventory",
						item.getItem().getItem(), item.getItem().getCount(),
						String.format("%.2f", item.position().distanceTo(bot.position())),
						usedSlots(bot), mainSlotCount(bot));
				}
			}
		}
	}

	/**
	 * True when the main inventory has an empty slot, i.e. when a pickup can
	 * actually land somewhere.
	 *
	 * <p>A full inventory silently defeats every pickup:
	 * {@code ItemEntity.playerTouch} hands the stack to
	 * {@code Inventory.add}, which returns false and leaves the drop on the
	 * ground. {@code getContainerSize()} is 43 (36 main slots plus head, chest,
	 * legs, feet, offhand, body armour and saddle), but {@code add} only fills
	 * the 36 main slots — counting the equipment slots marked a full backpack
	 * as "space left", so the collect task reported "cannot pick up
	 * minecraft:bone at … although it is within reach" while the bot stood on
	 * it and the agent never learned that dropping junk was the way out
	 * (measured 2026-12-06 18:40, slots 36/43).</p>
	 */
	public static boolean hasFreeSlot(AIBrainPlayer bot) {
		for (int slot = 0; slot < mainSlotCount(bot); slot++) {
			if (bot.getInventory().getItem(slot).isEmpty()) {
				return true;
			}
		}
		return false;
	}

	/** Occupied main-inventory slots, e.g. "36/36"; equipment is not storage. */
	public static int usedSlots(AIBrainPlayer bot) {
		int used = 0;
		for (int slot = 0; slot < mainSlotCount(bot); slot++) {
			if (!bot.getInventory().getItem(slot).isEmpty()) {
				used++;
			}
		}
		return used;
	}

	/** Slots {@code Inventory.add} can fill: the 36 main slots, no equipment. */
	public static int mainSlotCount(AIBrainPlayer bot) {
		return Math.min(net.minecraft.world.entity.player.Inventory.INVENTORY_SIZE,
			bot.getInventory().getContainerSize());
	}

	/**
	 * The face of {@code pos} that a player standing at the bot's eye would click —
	 * i.e. the face that points from the block towards the player. The earlier
	 * implementation passed the rounded eye→centre vector to
	 * {@link Direction#getNearest(int, int, int, Direction)} with a null fallback:
	 * that returns null whenever two axes tie (very common, e.g. dx=1, dy=-1), and
	 * the hoe tilling path then threw a bare NullPointerException
	 * ({@code disallowedFaces().contains(null)}). For a block below the eye it also
	 * returned DOWN, the one face the hoe transform refuses, so tilling answered
	 * {@code Pass[]} (measured 2026-12-07 13:47–13:54).
	 */
	public static Direction facing(AIBrainPlayer bot, BlockPos pos) {
		Vec3 eye = bot.getEyePosition();
		Vec3 delta = eye.subtract(Vec3.atCenterOf(pos)); // block centre -> eye
		double ax = Math.abs(delta.x);
		double ay = Math.abs(delta.y);
		double az = Math.abs(delta.z);
		if (ay > 1.0e-6 && ay >= ax && ay >= az) {
			return delta.y >= 0 ? Direction.UP : Direction.DOWN;
		}
		if (ax > 1.0e-6 && ax >= az) {
			return delta.x >= 0 ? Direction.EAST : Direction.WEST;
		}
		if (az > 1.0e-6) {
			return delta.z >= 0 ? Direction.SOUTH : Direction.NORTH;
		}
		return Direction.UP; // eye exactly at the block centre: never return null
	}

	/** Total number of items carried, used to detect successful pickups. */
	public static int countAllItems(AIBrainPlayer bot) {
		int total = 0;
		for (int slot = 0; slot < bot.getInventory().getContainerSize(); slot++) {
			total += bot.getInventory().getItem(slot).getCount();
		}
		return total;
	}
}
