package gg.kai.aibrain.bot.tasks;

import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.InteractionHand;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.phys.BlockHitResult;
import net.minecraft.world.phys.Vec3;

import java.util.List;

import gg.kai.aibrain.AIBrainMod;
import gg.kai.aibrain.bot.AIBrainPlayer;
import gg.kai.aibrain.bot.BotActions;
import gg.kai.aibrain.bot.BotTask;
import gg.kai.aibrain.bot.InventoryTools;
import gg.kai.aibrain.bot.Navigator;

/** Places one block at a target position, walking into reach first. */
public final class PlaceBlockTask implements BotTask {
	private final BlockPos target;
	private final Item item;
	private WalkTask walk;
	private boolean done;
	private boolean failed;
	private String reason = "";
	private String result;
	private int ticks;
	private int attempts;
	private String lastSignature = "";
	private int unchangedAttempts;

	public PlaceBlockTask(BlockPos target, Item item) {
		this.target = target.immutable();
		this.item = item;
	}

	@Override
	public void tick(AIBrainPlayer bot) {
		if (done) {
			return;
		}
		ticks++;
		ServerLevel level = bot.level();
		BlockState current = level.getBlockState(target);
		if (!current.isAir() && !current.canBeReplaced()) {
			// An occupied cell is not a success: this task placed nothing there.
			// Reporting ok:true made the agent believe it had built a wall while
			// it was only looking at natural terrain (see BACKLOG #1).
			finishOccupied(current);
			return;
		}
		if (ticks > 1200) {
			finish(false, "timeout placing at " + target.toShortString());
			return;
		}
		if (!InventoryTools.select(bot, item)) {
			finish(false, "no " + item + " in inventory");
			return;
		}

		if (!bot.isWithinBlockInteractionRange(target, 1.0)) {
			if (walk == null) {
				BlockPos stand = MineBlockTask.findStandSpot(level, target);
				if (stand == null) {
					finish(false, "no standable spot near " + target.toShortString());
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
					finish(false, "could not reach placement spot: " + walk.status());
				} else {
					walk = null;
				}
			}
			return;
		}

		// A cell whose six neighbours are all air/non-solid can never be filled by
		// clicking a face: vanilla rejects the use. Retrying that 40 times only
		// burns time and returns a vague reason (BACKLOG #3, measured 2026-12-06:
		// 10 calls of 40 attempts each). Say what is wrong immediately instead.
		if (!hasSolidNeighbour(level, target)) {
			finish(false, "no supporting face near " + target.toShortString()
				+ ": all six neighbours are air or non-solid, so nothing can be placed there. "
				+ "Choose a cell directly next to a solid block (e.g. one level above the ground) first.");
			return;
		}

		attempts++;
		if (tryPlaceAt(bot, target, item)) {
			finish(true, "placed " + bot.level().getBlockState(target).getBlock() + " at " + target.toShortString());
			return;
		}
		// Same neighbours, same result: stop after three tries and name the
		// neighbours, instead of waiting for the 40-attempt backstop.
		String signature = neighbourSignature(level, target);
		if (signature.equals(lastSignature)) {
			unchangedAttempts++;
		} else {
			lastSignature = signature;
			unchangedAttempts = 1;
		}
		if (unchangedAttempts >= 3) {
			finish(false, "placement at " + target.toShortString()
				+ " was refused 3 times with unchanged neighbours (" + signature + ")");
			return;
		}
		if (attempts > 40) {
			finish(false, "no supporting face allowed placement at " + target.toShortString());
		}
	}

	/** True when at least one of the six neighbours can carry an attached block. */
	private static boolean hasSolidNeighbour(ServerLevel level, BlockPos target) {
		for (Direction direction : Direction.values()) {
			BlockPos neighbour = target.relative(direction);
			if (!level.getBlockState(neighbour).getCollisionShape(level, neighbour).isEmpty()) {
				return true;
			}
		}
		return false;
	}

	/** Compact description of what surrounds the target, for the failure message. */
	private static String neighbourSignature(ServerLevel level, BlockPos target) {
		StringBuilder text = new StringBuilder();
		for (Direction direction : Direction.values()) {
			if (text.length() > 0) {
				text.append(' ');
			}
			BlockPos neighbour = target.relative(direction);
			text.append(direction.getName()).append('=').append(level.getBlockState(neighbour).getBlock());
		}
		return text.toString();
	}

	/** One placement attempt at a target block. Returns true when the world changed. */
	public static boolean tryPlaceAt(AIBrainPlayer bot, BlockPos target, Item item) {
		ServerLevel level = bot.level();
		BlockState current = level.getBlockState(target);
		if (!current.isAir() && !current.canBeReplaced()) {
			return false;
		}
		if (!InventoryTools.select(bot, item)) {
			return false;
		}
		ItemStack stack = bot.getMainHandItem();
		for (Direction direction : Direction.values()) {
			BlockPos support = target.relative(direction);
			BlockState supportState = level.getBlockState(support);
			if (supportState.getCollisionShape(level, support).isEmpty()) {
				continue;
			}
			Direction face = direction.getOpposite();
			Vec3 hitPoint = Vec3.atCenterOf(support).add(
				face.getStepX() * 0.5, face.getStepY() * 0.5, face.getStepZ() * 0.5);
			BlockHitResult hit = new BlockHitResult(hitPoint, face, support, false);
			// Aim at the face that is actually clicked, not at the empty target cell:
			// looking into thin air failed every roof cell above eye level.
			BotActions.lookAt(bot, hitPoint);
			bot.gameMode.useItemOn(bot, level, stack, InteractionHand.MAIN_HAND, hit);
			if (!level.getBlockState(target).isAir()) {
				gg.kai.aibrain.guard.Guard.noteOwnPlace(level, target);
				return true;
			}
			BotActions.lookAt(bot, Vec3.atCenterOf(target));
			bot.gameMode.useItemOn(bot, level, stack, InteractionHand.MAIN_HAND, hit);
			if (!level.getBlockState(target).isAir()) {
				gg.kai.aibrain.guard.Guard.noteOwnPlace(level, target);
				return true;
			}
		}
		return false;
	}

	private void finish(boolean ok, String message) {
		done = true;
		failed = !ok;
		reason = message;
		result = "{\"ok\":" + ok + ",\"changed\":" + ok + ",\"pos\":[" + target.getX() + "," + target.getY()
			+ "," + target.getZ() + "],\"detail\":\"" + message.replace("\"", "'") + "\"}";
		AIBrainMod.LOGGER.info("PlaceBlockTask {}: {}", ok ? "ok" : "failed", message);
	}

	/** Target already held a block: nothing was placed, so this is not a success. */
	private void finishOccupied(BlockState state) {
		done = true;
		failed = false;
		reason = "already occupied by " + state.getBlock() + ", nothing placed";
		result = "{\"ok\":true,\"changed\":false,\"placed\":false,\"occupied\":true,\"pos\":[" + target.getX()
			+ "," + target.getY() + "," + target.getZ() + "],\"detail\":\"" + reason + "\"}";
		AIBrainMod.LOGGER.info("PlaceBlockTask no-op: {}", reason);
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
		return "place[" + target.toShortString() + (reason.isBlank() ? "" : ": " + reason) + "]";
	}

	@Override
	public String resultJson() {
		return result;
	}

	@Override
	public void cancel(AIBrainPlayer bot) {
		if (walk != null) {
			walk.cancel(bot);
		}
		done = true;
	}
}
