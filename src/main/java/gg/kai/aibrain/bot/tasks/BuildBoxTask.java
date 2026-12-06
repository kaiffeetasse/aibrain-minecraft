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
	private final List<BlockPos> allPositions = new ArrayList<>();
	private final Item item;
	private final String label;
	private final int minX;
	private final int maxX;
	private final int minY;
	private final int maxY;
	private final int minZ;
	private final int maxZ;
	private int placed;
	private int skipped;
	private int blockedSelf;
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
		this.minX = Math.min(a.getX(), b.getX());
		this.maxX = Math.max(a.getX(), b.getX());
		this.minY = Math.min(a.getY(), b.getY());
		this.maxY = Math.max(a.getY(), b.getY());
		this.minZ = Math.min(a.getZ(), b.getZ());
		this.maxZ = Math.max(a.getZ(), b.getZ());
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
		allPositions.addAll(positions);
	}

	@Override
	public void tick(AIBrainPlayer bot) {
		if (done) {
			return;
		}
		ticks++;
		if (ticks > 20 * 60 * 8) {
			finish(bot, "timeout after placing " + placed + " blocks");
			return;
		}
		if (InventoryTools.count(bot, item) <= 0) {
			finish(bot, "ran out of " + item + " for " + label);
			return;
		}

		// Never place while the bot itself stands in the box: vanilla refuses to
		// put a block into an entity, so the shell cell in the bot's own column
		// stays air and the finished box has gaps there. Measured 2026-12-06:
		// 24 placed, one roof gap · 6 placed, two gaps in the centre column.
		if (standsInBox(bot.blockPosition())) {
			if (walk == null) {
				BlockPos out = MineBlockTask.findStandSpot(bot.level(), bot.blockPosition(), this::standsInBox);
				if (out == null) {
					finish(bot, "cannot step out of the box; no standable spot outside the footprint");
					return;
				}
				List<Vec3> path = Navigator.findPath(bot.level(), bot.blockPosition(), out);
				if (path == null) {
					finish(bot, "no path out of the box to " + out.toShortString());
					return;
				}
				walk = new WalkTask(path, out);
			}
			walk.tick(bot);
			if (walk.isDone()) {
				if (walk.isFailed()) {
					finish(bot, "cannot step out of the box: " + walk.status());
					return;
				}
				walk = null;
			}
			return;
		}

		if (current == null) {
			current = nextTarget(bot);
			if (current == null) {
				finish(bot, "queue empty, placed " + placed + " blocks");
				return;
			}
		}

		if (!bot.isWithinBlockInteractionRange(current, 1.0)) {
			if (walk == null) {
				BlockPos stand = MineBlockTask.findStandSpot(bot.level(), current, this::standsInBox);
				if (stand == null) {
					skipped++;
					current = null;
					return;
				}
				List<Vec3> path = Navigator.findPath(bot.level(), bot.blockPosition(), stand);
				if (path == null) {
					finish(bot, "no path to " + current.toShortString());
					return;
				}
				walk = new WalkTask(path, stand);
			}
			walk.tick(bot);
			if (walk.isDone()) {
				if (walk.isFailed()) {
					finish(bot, "cannot reach " + current.toShortString() + ": " + walk.status());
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

	/**
	 * Pre-flight for a requested box: returns a readable problem, or null when
	 * the box can still become a shelter at the requested site.
	 *
	 * Two failures were measured in the lab (2026-12-06) and are now rejected
	 * before a single block is placed:
	 *  - the cell directly above the roof layer is already solid, so the "hut"
	 *    is a hole in a hillside (independent check: "above roof=buried");
	 *  - the bot's own body is inside the box, so the shell seals the bot in and
	 *    every following move_to ends in "no path" against its own walls.
	 */
	public static String preflight(AIBrainPlayer bot, BlockPos a, BlockPos b, Item item, boolean hollow) {
		int minX = Math.min(a.getX(), b.getX());
		int maxX = Math.max(a.getX(), b.getX());
		int minY = Math.min(a.getY(), b.getY());
		int maxY = Math.max(a.getY(), b.getY());
		int minZ = Math.min(a.getZ(), b.getZ());
		int maxZ = Math.max(a.getZ(), b.getZ());
		if (maxX - minX > 15 || maxY - minY > 15 || maxZ - minZ > 15) {
			return "box is larger than 16 blocks on a side; split it into smaller boxes";
		}
		BlockPos feet = bot.blockPosition();
		if (inside(feet, minX, maxX, minY, maxY, minZ, maxZ)
			|| inside(feet.above(), minX, maxX, minY, maxY, minZ, maxZ)) {
			return "you are standing inside the box (feet " + feet.toShortString()
				+ "); a shell built around yourself seals you in — step outside the footprint first,"
				+ " e.g. move_to " + (maxX + 2) + " " + feet.getY() + " " + feet.getZ();
		}
		for (int x = minX; x <= maxX; x++) {
			for (int z = minZ; z <= maxZ; z++) {
				BlockPos above = new BlockPos(x, maxY + 1, z);
				BlockState state = bot.level().getBlockState(above);
				if (!state.isAir() && !state.canBeReplaced()) {
					return "the site is covered: " + above.toShortString() + " above the roof would be "
						+ net.minecraft.core.registries.BuiltInRegistries.BLOCK.getKey(state.getBlock())
						+ ", so the box would sit inside the terrain; pick a spot with open sky"
						+ " (raise y1 or move away from the slope)";
				}
			}
		}
		// Material check: without it build_box starts a shell it cannot finish and
		// dies halfway ("ran out of minecraft:dirt"), which the lab measured on
		// 2026-12-06 as 0 walls after a full 200-step run.
		int needed = 0;
		for (int y = minY; y <= maxY; y++) {
			for (int x = minX; x <= maxX; x++) {
				for (int z = minZ; z <= maxZ; z++) {
					boolean edge = x == minX || x == maxX || y == minY || y == maxY || z == minZ || z == maxZ;
					if (hollow && !edge) {
						continue;
					}
					BlockState state = bot.level().getBlockState(new BlockPos(x, y, z));
					if (state.isAir() || state.canBeReplaced()) {
						needed++;
					}
				}
			}
		}
		int have = InventoryTools.count(bot, item);
		if (needed > have) {
			return "not enough " + net.minecraft.core.registries.BuiltInRegistries.ITEM.getKey(item)
				+ ": this box still needs " + needed + " block(s) but you carry " + have
				+ " (" + (needed - have) + " short). Gather more first (mine_nearest or ensure_item)"
				+ " or build a smaller box; nothing was placed.";
		}
		return null;
	}

	/** True when these feet coordinates are inside the box volume itself. */
	private boolean insideVolume(BlockPos pos) {
		return inside(pos, minX, maxX, minY, maxY, minZ, maxZ);
	}

	/**
	 * A stand position is unusable when the bot's feet or head would occupy a cell
	 * of the box: the shell then has a hole exactly where the bot stands, because
	 * vanilla never places a block into an entity. Standing on top of the roof
	 * (y = maxY + 1) stays allowed, that is often the only spot for the last
	 * roof cell.
	 */
	private boolean standsInBox(BlockPos feet) {
		return insideVolume(feet) || insideVolume(feet.above());
	}

	private static boolean inside(BlockPos pos, int minX, int maxX, int minY, int maxY, int minZ, int maxZ) {
		return pos.getX() >= minX && pos.getX() <= maxX
			&& pos.getY() >= minY && pos.getY() <= maxY
			&& pos.getZ() >= minZ && pos.getZ() <= maxZ;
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

	private void finish(AIBrainPlayer bot, String message) {
		List<BlockPos> gaps = gaps(bot);
		done = true;
		failed = !gaps.isEmpty();
		reason = failed
			? message + " · " + gaps.size() + " gap(s) left: " + firstGaps(gaps)
			: message;
		result = "{\"ok\":" + !failed + ",\"placed\":" + placed + ",\"skipped\":" + skipped
			+ ",\"gaps\":" + gaps.size() + ",\"gapPositions\":\"" + firstGaps(gaps)
			+ "\",\"blockedBySelf\":" + blockedSelf + ",\"box\":\"" + label
			+ "\",\"detail\":\"" + reason.replace("\"", "'") + "\"}";
		AIBrainMod.LOGGER.info("BuildBoxTask {}: {}", failed ? "failed" : "ok", reason);
	}

	/**
	 * Every cell of the box that is still air after the run. The bot's own feet
	 * and head cells are excluded: vanilla refuses to place a block into an
	 * entity, so counting them would make every hollow box "fail" forever. They
	 * are reported as blockedBySelf instead.
	 */
	private List<BlockPos> gaps(AIBrainPlayer bot) {
		BlockPos feet = bot.blockPosition();
		List<BlockPos> gaps = new ArrayList<>();
		blockedSelf = 0;
		for (BlockPos pos : allPositions) {
			if (pos.equals(feet) || pos.equals(feet.above())) {
				blockedSelf++;
				continue;
			}
			BlockState state = bot.level().getBlockState(pos);
			if (state.isAir() || state.canBeReplaced()) {
				gaps.add(pos);
			}
		}
		return gaps;
	}

	private static String firstGaps(List<BlockPos> gaps) {
		StringBuilder text = new StringBuilder();
		for (int index = 0; index < Math.min(5, gaps.size()); index++) {
			if (index > 0) {
				text.append(' ');
			}
			text.append(gaps.get(index).toShortString());
		}
		return text.toString();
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
