package gg.kai.aibrain.bot.tasks;

import net.minecraft.core.BlockPos;
import net.minecraft.world.InteractionHand;
import net.minecraft.world.InteractionResult;
import net.minecraft.world.entity.item.ItemEntity;
import net.minecraft.world.entity.projectile.FishingHook;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.Items;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.phys.Vec3;

import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

import gg.kai.aibrain.AIBrainMod;
import gg.kai.aibrain.bot.AIBrainPlayer;
import gg.kai.aibrain.bot.BotActions;
import gg.kai.aibrain.bot.BotTask;
import gg.kai.aibrain.bot.InventoryTools;
import gg.kai.aibrain.mixin.FishingHookAccessor;

/**
 * Casts a fishing rod, waits for the bite and reels the catch in.
 *
 * <p>Vanilla fishing is a client-side loop: right click to cast, watch the
 * bobber until a fish bites, right click again. A server-side player has no
 * client, so {@code use_block} on water does nothing (it needs a block hit) and
 * nothing ever triggered {@link net.minecraft.world.item.FishingRodItem#use}.
 * This task drives it server side: {@code gameMode.useItem} casts the bobber,
 * the mixin accessor reports the real bite flag, and the second use reels in.
 * Reeling in on a timer instead would retrieve the bobber before a fish is
 * hooked and never catch anything.</p>
 *
 * <p>Casting is aimed, not blind: the player faces the nearest water block and
 * the task checks whether the bobber really ended up in water. Run 2026-12-07
 * 11:28–11:58 spent about 25 casts in a cave pool, the bobber always landed on
 * the block above the water, and the task only noticed "no bite" after 35 s per
 * cast. Now a cast that lands outside water is reeled in at once and the next
 * water block is tried, so the agent gets an honest reason instead of a
 * timeout.</p>
 */
public final class FishingTask implements BotTask {
	/** Vanilla needs 5-30 s per bite depending on the spot; 35 s is the honest upper bound. */
	private static final int CAST_TICKS = 20 * 35;
	/** Casts that may land outside water before the task gives up. */
	private static final int MAX_LANDING_TRIES = 8;
	/** Casts into water that may run without a bite before the task gives up. */
	private static final int MAX_CASTS = 6;
	/**
	 * Blank casts at one spot before the task reports the spot instead of
	 * burning all six: at the bank the bobber floats on the surface above a
	 * one-block water column and no fish ever bites (measured 22:20, 2 x 701
	 * ticks), while the same rod in two-block-deep water bites after 19 s.
	 */
	private static final int MAX_BLANK_CASTS = 2;
	private static final int TOTAL_TICKS = 20 * 150;
	/** Grace ticks for the bobber to fall into the water after the cast. */
	private static final int SETTLE_TICKS = 12;

	private int ticks;
	private int casts;
	private int castStartedAt;
	private int lastCatchTick;
	private int caught;
	private int landingTries;
	private int blankCasts;
	private boolean loggedBite;
	/** The bobber touched water at least once during this cast. */
	private boolean touchedWater;
	private boolean bobberOut;
	private boolean done;
	private boolean failed;
	private String reason = "";
	private String result = "";
	private BlockPos aim;
	private final Set<BlockPos> tried = new HashSet<>();
	/** After a bite the item lands one or two ticks later; wait for it before reporting. */
	private boolean pendingCatch;
	private int pendingBefore;
	private int pendingUntil;

	@Override
	public void tick(AIBrainPlayer bot) {
		if (done) {
			return;
		}
		ticks++;
		if (pendingCatch) {
			int now = fishCount(bot);
			if (now > pendingBefore) {
				caught += now - pendingBefore;
				lastCatchTick = ticks;
				finish(true, "caught " + (now - pendingBefore) + " fish (" + describe(bot)
					+ ") on cast " + casts);
				return;
			}
			if (ticks > pendingUntil) {
				pendingCatch = false;
				if (casts >= MAX_CASTS) {
					finish(false, "reeled in " + casts + " time(s) without a catch: " + describe(bot));
					return;
				}
			} else {
				return;
			}
		}
		if (ticks > TOTAL_TICKS) {
			finish(false, "fishing timeout after " + casts + " cast(s), fish caught: " + caught);
			return;
		}
		if (!isHoldingRod(bot)) {
			if (!InventoryTools.select(bot, Items.FISHING_ROD)) {
				finish(false, "no minecraft:fishing_rod in the inventory");
			}
			return;
		}
		FishingHook hook = bot.fishing;
		bobberOut = hook != null;
		if (hook == null) {
			cast(bot);
			return;
		}
		if (hook.isRemoved()) {
			finish(false, "the bobber vanished before a bite (lost in water or chunk unloaded)");
			return;
		}
		// The bobber takes a few ticks to fly. Only after that can we judge
		// whether the cast really reached water. isInWater() alone is too
		// strict: a bobber resting on the surface reports false while its
		// block is water (measured 12:15:47, block 620,58,591 water). Vanilla
		// fishes from that floating position, so the block state decides.
		BlockState hookBlock = bot.level().getBlockState(hook.blockPosition());
		BlockState belowHook = bot.level().getBlockState(hook.blockPosition().below());
		// A bobber that floats on the surface is not "in water" any more
		// (measured 22:18: y=60.28 over a water block at y=59, block=water,
		// inWater=true, then y=60.55 with inWater=false). Vanilla fishes from
		// that floating position, so one water contact during the cast is
		// enough — only a cast that never touched water is a miss.
		if (hook.isInWater() || hookBlock.is(Blocks.WATER) || belowHook.is(Blocks.WATER)) {
			touchedWater = true;
		}
		// BACKLOG 29: log the first ten ticks of every cast (yaw, aim vector,
		// bobber position, water state) so the throw can be judged from data
		// instead of guessed.
		if (ticks - castStartedAt <= 10) {
			Vec3 look = bot.getLookAngle();
			Vec3 delta = hook.getDeltaMovement();
			AIBrainMod.LOGGER.info(
				"FishingTask diag t={} hook#{} removed={} yaw={} pitch={} look={}/{}/{} hook={} block={} inWater={} delta={}/{}/{} dist={}",
				ticks - castStartedAt, Integer.toHexString(System.identityHashCode(hook)), hook.isRemoved(),
				num(bot.getYRot()), num(bot.getXRot()), num(look.x), num(look.y), num(look.z),
				fmt(hook.position()), hookBlock.getBlock().toString().replace("Block{minecraft:", "").replace("}", ""),
				hook.isInWater(), num(delta.x), num(delta.y), num(delta.z), num(hook.distanceTo(bot)));
		}
		// Vanilla's bobber floats on the surface; on this server a surface
		// bobber never bit in 2 x 701 ticks, while a submerged one bit after
		// 386 ticks. Forcing it under the surface every tick changed nothing
		// (measured 22:31, 2 x 701 ticks again) — the open cause is BACKLOG 29.
		if (ticks - castStartedAt > SETTLE_TICKS && !touchedWater) {
			BlockPos landed = hook.blockPosition();
			AIBrainMod.LOGGER.info(
				"FishingTask cast {} landed at {} on {} (not water), reeling in and aiming at the next water block",
				casts, landed.toShortString(), hookBlock.getBlock());
			if (aim != null) {
				tried.add(aim);
			}
			aim = null;
			useRod(bot);
			return;
		}
		if (((FishingHookAccessor) hook).aibrain$biting()) {
			if (!loggedBite) {
				loggedBite = true;
				AIBrainMod.LOGGER.info("FishingTask bite after {} ticks — reeling in", ticks - castStartedAt);
			}
			int before = fishCount(bot);
			useRod(bot);
			BotActions.pickupNearbyItems(bot, 4.0);
			int after = fishCount(bot);
			if (after > before) {
				caught += after - before;
				lastCatchTick = ticks;
				finish(true, "caught " + (after - before) + " fish (" + describe(bot)
					+ ") on cast " + casts);
				return;
			}
			if (bot.fishing == null) {
				// The drop appears a tick or two after reeling in. Measured 12:33:
				// the cod was in the inventory while fishCount right here saw 0.
				pendingCatch = true;
				pendingBefore = before;
				pendingUntil = ticks + 40;
			}
			return;
		}
		if (ticks - castStartedAt > CAST_TICKS) {
			blankCasts++;
			AIBrainMod.LOGGER.info("FishingTask no bite in {} ticks at {}, reeling in (blank cast {}/{})",
				ticks - castStartedAt, bot.blockPosition().toShortString(), blankCasts, MAX_BLANK_CASTS);
			if (blankCasts >= MAX_BLANK_CASTS) {
				BlockPos where = hook.blockPosition();
				useRod(bot);
				finish(false, blankCasts + " casts in a row without a bite: the bobber floated at "
					+ where.toShortString() + " over water that is too shallow — move to water at least "
					+ "two blocks deep, or stand in the water, and fish again");
				return;
			}
			useRod(bot);
		}
	}

	/**
	 * Aims at the nearest water block and casts the rod. The bobber is verified
	 * in {@link #tick(AIBrainPlayer)}: a cast that misses water is retried with
	 * the next water block instead of waiting 35 s for a bite that cannot come.
	 */
	private void cast(AIBrainPlayer bot) {
		if (casts >= MAX_CASTS) {
			finish(false, casts + " cast(s) without a single bite (fish caught: " + caught + ")");
			return;
		}
		if (landingTries >= MAX_LANDING_TRIES) {
			finish(false, landingTries + " cast(s) landed outside water, no fish caught: "
				+ describe(bot) + " — stand closer to a wide water surface");
			return;
		}
		if (aim == null) {
			aim = nextWaterBlock(bot);
			if (aim == null) {
				finish(false, "no water block within 8 blocks of " + bot.blockPosition().toShortString()
					+ " (searched 8 x 3 x 8); walk to water first");
				return;
			}
		}
		face(bot, aim);
		casts++;
		landingTries++;
		castStartedAt = ticks;
		loggedBite = false;
		touchedWater = false;
		InteractionResult use = useRod(bot);
		if (bot.fishing == null) {
			finish(false, "the fishing rod created no bobber (use returned " + use
				+ ") — the bot is probably not aiming at water");
			return;
		}
		AIBrainMod.LOGGER.info("FishingTask cast {}: aimed at water {}, bobber at {}",
			casts, aim.toShortString(), bot.fishing.blockPosition().toShortString());
	}

	/**
	 * Nearest water block that has not been tried yet, at least 2 blocks away so
	 * the bobber does not spawn inside the player. Search box: 8 blocks
	 * horizontally, 3 up/down.
	 */
	private BlockPos nextWaterBlock(AIBrainPlayer bot) {
		BlockPos feet = bot.blockPosition();
		List<BlockPos> candidates = new ArrayList<>();
		for (int dx = -8; dx <= 8; dx++) {
			for (int dz = -8; dz <= 8; dz++) {
				for (int dy = -3; dy <= 3; dy++) {
					BlockPos pos = feet.offset(dx, dy, dz);
					if (dx * dx + dz * dz < 4) {
						continue;
					}
					BlockState state = bot.level().getBlockState(pos);
					if (!state.is(Blocks.WATER) || tried.contains(pos)) {
						continue;
					}
					candidates.add(pos.immutable());
				}
			}
		}
		candidates.sort((a, b) -> Double.compare(a.distSqr(feet), b.distSqr(feet)));
		return candidates.isEmpty() ? null : candidates.get(0);
	}

	/** Points the head at the centre of the given block. */
	private static void face(AIBrainPlayer bot, BlockPos target) {
		Vec3 eye = bot.getEyePosition();
		double dx = target.getX() + 0.5 - eye.x;
		double dy = target.getY() + 0.5 - eye.y;
		double dz = target.getZ() + 0.5 - eye.z;
		double horizontal = Math.sqrt(dx * dx + dz * dz);
		float yaw = (float) Math.toDegrees(Math.atan2(-dx, dz));
		float pitch = (float) -Math.toDegrees(Math.atan2(dy, horizontal));
		bot.setYRot(yaw);
		bot.setXRot(pitch);
		bot.setYHeadRot(yaw);
		// The previous rotation must be overwritten as well: a server player
		// has no client, so the interpolation origin would otherwise still be
		// the look direction of the last task.
		bot.yRotO = yaw;
		bot.xRotO = pitch;
	}

	private static String num(double value) {
		return String.format(java.util.Locale.ROOT, "%.2f", value);
	}

	private static String fmt(Vec3 pos) {
		return num(pos.x) + "," + num(pos.y) + "," + num(pos.z);
	}

	private static boolean isHoldingRod(AIBrainPlayer bot) {
		return "minecraft:fishing_rod".equals(InventoryTools.heldItem(bot));
	}

	private static InteractionResult useRod(AIBrainPlayer bot) {
		return bot.gameMode.useItem(bot, bot.level(), bot.getMainHandItem(), InteractionHand.MAIN_HAND);
	}

	private static int fishCount(AIBrainPlayer bot) {
		int count = 0;
		for (int i = 0; i < bot.getInventory().getContainerSize(); i++) {
			ItemStack stack = bot.getInventory().getItem(i);
			if (stack.is(Items.COD) || stack.is(Items.SALMON) || stack.is(Items.TROPICAL_FISH)
				|| stack.is(Items.PUFFERFISH)) {
				count += stack.getCount();
			}
		}
		return count;
	}

	/**
	 * Inventory first, drops second: the caught fish is in the inventory a tick
	 * or two before the item entity is visible, so "no drop within 6 blocks"
	 * was true and misleading at the same time (BACKLOG 23, run 21:06).
	 */
	private static String describe(AIBrainPlayer bot) {
		StringBuilder text = new StringBuilder("inventory now holds ")
			.append(fishCount(bot)).append(" fish");
		List<ItemEntity> drops = bot.level().getEntitiesOfClass(ItemEntity.class,
			bot.getBoundingBox().inflate(6.0));
		boolean first = true;
		for (ItemEntity drop : drops) {
			text.append(first ? ", on the ground: " : ", ");
			first = false;
			text.append(drop.getItem().getItem()).append(" x").append(drop.getItem().getCount());
		}
		return text.toString();
	}

	private void finish(boolean ok, String why) {
		done = true;
		failed = !ok;
		reason = why;
		StringBuilder json = new StringBuilder("{");
		json.append("\"ok\":").append(ok);
		json.append(",\"casts\":").append(casts);
		json.append(",\"fish_caught\":").append(caught);
		json.append(",\"ticks\":").append(ticks);
		if (lastCatchTick > 0) {
			json.append(",\"caught_at_tick\":").append(lastCatchTick);
		}
		json.append(",\"detail\":\"").append(why.replace("\\", "\\\\").replace("\"", "\\\"")).append("\"}");
		result = json.toString();
		if (!ok) {
			AIBrainMod.LOGGER.info("FishingTask failed: {}", why);
		}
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
		return "fish[" + casts + " cast(s)" + (bobberOut ? ", bobber out" : "") + "]";
	}

	@Override
	public String resultJson() {
		return result;
	}
}
