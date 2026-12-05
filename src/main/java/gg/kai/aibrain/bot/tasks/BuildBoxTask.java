package gg.kai.aibrain.bot.tasks;

import net.minecraft.core.BlockPos;
import net.minecraft.world.item.Item;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.phys.Vec3;

import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.Deque;
import java.util.List;

import gg.kai.aibrain.AIBrainMod;
import gg.kai.aibrain.bot.AIBrainPlayer;
import gg.kai.aibrain.bot.BotActions;
import gg.kai.aibrain.bot.BotTask;
import gg.kai.aibrain.bot.InventoryTools;
import gg.kai.aibrain.bot.Navigator;

/**
 * Deterministic box builder, adapted from the way Altoclef and Baritone split
 * building into small deterministic steps: bottom layer first, nearest block
 * first, one placement per tick, with a real placement check after every
 * block. The model only supplies the box and the material.
 */
public final class BuildBoxTask implements BotTask {
	private final Deque<BlockPos> queue = new ArrayDeque<>();
	private final Item item;
	private final String label;
	private int placed;
	private int skipped;
	private int ticks;
	private WalkTask walk;
	private BlockPos current;
	private boolean done;
	private boolean failed;
	private String reason = "";
	private String result;

	public BuildBoxTask(BlockPos a, BlockPos b, Item item, boolean hollow) {
		this.item = item;
		this.label = a.toShortString() + ".." + b.toShortString() + (hollow ? " hollow" : " solid");
		int minX = Math.min(a.getX(), b.getX());
		int maxX = Math.max(a.getX(), b.getX());
		int minY = Math.min(a.getY(), b.getY());
		int maxY = Math.max(a.getY(), b.getY());
		int minZ = Math.min(a.getZ(), b.getZ());
		int maxZ = Math.max(a.getZ(), b.getZ());
		List<BlockPos> positions = new ArrayList<>();
		for (int y = minY; y <= maxY; y++) {
			for (int x = minX; x <= maxX; x++) {
				for (int z = minZ; z <= maxZ; z++) {
					boolean edge = x == minX || x == maxX || y == minY || y == maxY || z == minZ || z == maxZ;
					if (hollow && !edge) {
						continue;
					}
					positions.add(new BlockPos(x, y, z));
				}
			}
		}
		double cx = (minX + maxX) / 2.0;
		double cz = (minZ + maxZ) / 2.0;
		positions.sort(Comparator.<BlockPos>comparingInt(pos -> pos.getY())
			.thenComparingDouble(pos -> (pos.getX() - cx) * (pos.getX() - cx) + (pos.getZ() - cz) * (pos.getZ() - cz)));
		queue.addAll(positions);
	}

	@Override
	public void tick(AIBrainPlayer bot) {
		if (done) {
			return;
		}
		ticks++;
		if (ticks > 20 * 60 * 8) {
			finish(false, "timeout after placing " + placed + " blocks");
			return;
		}
		if (InventoryTools.count(bot, item) <= 0) {
			finish(false, "ran out of " + InventoryTools.summary(bot).keySet() + " for " + label);
			return;
		}

		if (current == null) {
			current = nextTarget(bot);
			if (current == null) {
				finish(true, "placed " + placed + " blocks, skipped " + skipped + " already filled");
				return;
			}
		}

		if (!bot.isWithinBlockInteractionRange(current, 1.0)) {
			if (walk == null) {
				BlockPos stand = MineBlockTask.findStandSpot(bot.level(), current);
				if (stand == null) {
					skipped++;
					current = null;
					return;
				}
				List<Vec3> path = Navigator.findPath(bot.level(), bot.blockPosition(), stand);
				if (path == null) {
					finish(false, "no path to " + current.toShortString());
					return;
				}
				walk = new WalkTask(path, stand);
			}
			walk.tick(bot);
			if (walk.isDone()) {
				if (walk.isFailed()) {
					finish(false, "cannot reach " + current.toShortString() + ": " + walk.status());
					return;
				}
				walk = null;
			}
			return;
		}

		BlockState before = bot.level().getBlockState(current);
		boolean placedNow = PlaceBlockTask.tryPlaceAt(bot, current, item);
		BlockState after = bot.level().getBlockState(current);
		if (placedNow || (!after.isAir() && !after.equals(before))) {
			placed++;
		} else {
			skipped++;
			AIBrainMod.LOGGER.debug("BuildBoxTask could not place at {}", current);
		}
		current = null;
	}

	private BlockPos nextTarget(AIBrainPlayer bot) {
		while (!queue.isEmpty()) {
			BlockPos pos = queue.poll();
			BlockState state = bot.level().getBlockState(pos);
			if (state.isAir() || state.canBeReplaced()) {
				return pos;
			}
			skipped++;
		}
		return null;
	}

	private void finish(boolean ok, String message) {
		done = true;
		failed = !ok;
		reason = message;
		result = "{\"ok\":" + ok + ",\"placed\":" + placed + ",\"skipped\":" + skipped
			+ ",\"box\":\"" + label + "\",\"detail\":\"" + message.replace("\"", "'") + "\"}";
		AIBrainMod.LOGGER.info("BuildBoxTask {}: {}", ok ? "ok" : "failed", message);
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
		return "build[" + label + " " + placed + " placed" + (reason.isBlank() ? "" : ": " + reason) + "]";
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

	static void look(AIBrainPlayer bot, BlockPos pos) {
		BotActions.lookAt(bot, Vec3.atCenterOf(pos));
	}
}
