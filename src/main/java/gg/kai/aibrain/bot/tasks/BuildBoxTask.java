package gg.kai.aibrain.bot.tasks;

import net.minecraft.core.BlockPos;
import net.minecraft.world.item.Item;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.phys.Vec3;

import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.Deque;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Set;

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
	/** Shell cells the bot could not reach at all (no stand spot beside them). */
	private final List<BlockPos> unreachable = new ArrayList<>();
	/** Shell cells it stood next to but could not place into (no supporting face). */
	private final List<BlockPos> unplaced = new ArrayList<>();
	/** Cells that already had their one second placement attempt. */
	private final Set<BlockPos> retried = new LinkedHashSet<>();
	private final Item item;
	private final String label;
	private final int minX;
	private final int maxX;
	private final int minY;
	private final int maxY;
	private final int minZ;
	private final int maxZ;
	private final String doorSide;
	private int placed;
	private int skipped;
	private boolean entered;
	private int blockedSelf;
	private int ticks;
	private WalkTask walk;
	private WalkTask enter;
	private BlockPos current;
	private boolean done;
	private boolean failed;
	private String reason = "";
	private String result;

	public BuildBoxTask(BlockPos a, BlockPos b, Item item, boolean hollow) {
		this(a, b, item, hollow, "");
	}

	public BuildBoxTask(BlockPos a, BlockPos b, Item item, boolean hollow, String doorSide) {
		this.item = item;
		this.doorSide = doorSide == null ? "" : doorSide.trim().toLowerCase(java.util.Locale.ROOT);
		this.label = a.toShortString() + ".." + b.toShortString() + (hollow ? " hollow" : " solid");
		this.minX = Math.min(a.getX(), b.getX());
		this.maxX = Math.max(a.getX(), b.getX());
		this.minY = Math.min(a.getY(), b.getY());
		this.maxY = Math.max(a.getY(), b.getY());
		this.minZ = Math.min(a.getZ(), b.getZ());
		this.maxZ = Math.max(a.getZ(), b.getZ());
		List<BlockPos> positions = buildOrder(minX, maxX, minY, maxY, minZ, maxZ, hollow, doorSide);
		queue.addAll(positions);
		allPositions.addAll(positions);
	}

	/**
	 * Order in which the shell cells are placed: one layer at a time, bottom
	 * first. Inside a layer the nearest cell to the middle comes first, which
	 * keeps the bot from stepping around the box — except for the roof layer,
	 * where it is reversed: a roof cell needs a neighbour to attach to, and only
	 * the rim cells rest on the walls. Measured 2026-12-06 18:12: the middle
	 * roof cell and the roof cell over the doorway were the first two of the
	 * layer, had nothing to attach to, and stayed open until the model placed
	 * them by hand ("left 2 roof gaps (96,140,-32 and 96,140,-31)").
	 */
	static List<BlockPos> buildOrder(int minX, int maxX, int minY, int maxY, int minZ, int maxZ,
			boolean hollow, String door) {
		String side = door == null ? "" : door.trim().toLowerCase(java.util.Locale.ROOT);
		double cx = (minX + maxX) / 2.0;
		double cz = (minZ + maxZ) / 2.0;
		Comparator<BlockPos> byMiddle = Comparator.<BlockPos>comparingDouble(
			pos -> (pos.getX() - cx) * (pos.getX() - cx) + (pos.getZ() - cz) * (pos.getZ() - cz));
		List<BlockPos> ordered = new ArrayList<>();
		for (int y = minY; y <= maxY; y++) {
			List<BlockPos> layer = new ArrayList<>();
			for (int x = minX; x <= maxX; x++) {
				for (int z = minZ; z <= maxZ; z++) {
					if (shellCell(x, y, z, minX, maxX, minY, maxY, minZ, maxZ, hollow, side)) {
						layer.add(new BlockPos(x, y, z));
					}
				}
			}
			// Roof last cell: the rim. Everywhere else the middle is nearest.
			layer.sort(y == maxY ? byMiddle.reversed() : byMiddle);
			ordered.addAll(layer);
		}
		return ordered;
	}

	/** Same rule for the static pre-flight, which has no instance bounds. */
	static boolean shellCell(int x, int y, int z, int minX, int maxX, int minY, int maxY,
			int minZ, int maxZ, boolean hollow, String side) {
		boolean edge = x == minX || x == maxX || y == minY || y == maxY || z == minZ || z == maxZ;
		if (hollow && !edge) {
			return false;
		}
		return !isDoor(x, y, z, minX, maxX, minY, maxY, minZ, maxZ, side);
	}

	/** A doorway is two blocks high at standing level (above the floor layer). */
	static boolean isDoor(int x, int y, int z, int minX, int maxX, int minY, int maxY,
			int minZ, int maxZ, String side) {
		if (side == null || side.isEmpty() || (y != minY + 1 && y != minY + 2)) {
			return false;
		}
		int midX = (minX + maxX) / 2;
		int midZ = (minZ + maxZ) / 2;
		// Two cells wide: a clientless player cannot thread a one-block gap
		// reliably (measured 2026-12-06: it stood 0.1 blocks outside and move_to
		// reported "no path" forever). Exactly two cells, never the whole wall.
		int second = midX + 1 <= maxX ? midX + 1 : midX - 1;
		int secondZ = midZ + 1 <= maxZ ? midZ + 1 : midZ - 1;
		return switch (side) {
			case "n" -> z == minZ && (x == midX || x == second);
			case "s" -> z == maxZ && (x == midX || x == second);
			case "w" -> x == minX && (z == midZ || z == secondZ);
			case "e" -> x == maxX && (z == midZ || z == secondZ);
			default -> false;
		};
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
				if (!enterBox(bot)) {
					return;
				}
				finish(bot, "queue empty, placed " + placed + " blocks");
				return;
			}
		}

		if (!bot.isWithinBlockInteractionRange(current, 1.0)) {
			if (walk == null) {
				BlockPos stand = MineBlockTask.findStandSpot(bot.level(), current, this::standsInBox);
				if (stand == null) {
					skipped++;
					unreachable.add(current);
					AIBrainMod.LOGGER.info("BuildBoxTask unreachable cell {}: no standable spot beside it", current.toShortString());
					current = null;
					return;
				}
				List<Vec3> path = Navigator.findPath(bot.level(), bot.blockPosition(), stand);
				if (path == null) {
					skipped++;
					unreachable.add(current);
					AIBrainMod.LOGGER.info("BuildBoxTask unreachable cell {}: no path to stand spot {}",
						current.toShortString(), stand.toShortString());
					current = null;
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
		} else if (retried.add(current)) {
			// One second attempt at the end of the queue: a cell that has no
			// supporting face yet gets one once its neighbour is placed. Only
			// the second miss is final.
			queue.addLast(current);
			AIBrainMod.LOGGER.debug("BuildBoxTask retrying {} at the end of the queue", current);
		} else {
			skipped++;
			unplaced.add(current);
			AIBrainMod.LOGGER.debug("BuildBoxTask could not place at {}", current);
		}
		current = null;
	}

	/** After the shell is complete, walk in through the doorway. */
	private boolean enterBox(AIBrainPlayer bot) {
		if (doorSide.isEmpty()) {
			return true;
		}
		// The feet cell of the interior, not the floor layer: the floor is a
		// shell layer and solid once the box is built, so the old target
		// (minX+maxX)/2, minY, ... always read as "not air" and the promised
		// walk inside never happened.
		BlockPos inside = interiorFeet(minX, maxX, minY, minZ, maxZ);
		Vec3 centre = Vec3.atBottomCenterOf(inside);
		// Being in the right cell is not enough: the check reads floor(Pos), but
		// AC2 wants the body within 0.3 of the cell centre. A bot that placed the
		// last roof cell from inside ends up up to 0.5 aside (measured
		// 2026-12-07 23:40: z = 601.94 in cell 601), so walking in means
		// walking onto the middle point.
		double offX = bot.getX() - centre.x;
		double offZ = bot.getZ() - centre.z;
		if (inGoalCell(bot, inside) && Math.sqrt(offX * offX + offZ * offZ) <= 0.25) {
			entered = true;
			return true;
		}
		if (!bot.level().getBlockState(inside).isAir() || !bot.level().getBlockState(inside.above()).isAir()) {
			finish(bot, "shell built but the middle cell " + inside.toShortString() + " is not free");
			return false;
		}
		if (enter == null) {
			List<Vec3> path = Navigator.findPath(bot.level(), bot.blockPosition(), inside);
			if (path == null && inGoalCell(bot, inside)) {
				// Same cell: the planner has no route from a cell to itself, but
				// the body only has to slide onto its centre.
				path = List.of(centre);
			}
			if (path == null) {
				finish(bot, "shell built but no path inside through the " + doorSide + " door");
				return false;
			}
			enter = new WalkTask(path, inside);
		}
		enter.tick(bot);
		if (!enter.isDone()) {
			return false;
		}
		WalkTask completed = enter;
		enter = null;
		if (completed.isFailed()) {
			finish(bot, "could not walk in: " + completed.status());
			return false;
		}
		entered = true;
		return true;
	}

	/** The cell the bot has to stand in: one above the floor layer, in the middle. */
	static BlockPos interiorFeet(int minX, int maxX, int minY, int minZ, int maxZ) {
		return new BlockPos((minX + maxX) / 2, minY + 1, (minZ + maxZ) / 2);
	}

	/** Same column as the target and at most one block off in height. */
	private static boolean inGoalCell(AIBrainPlayer bot, BlockPos target) {
		return bot.blockPosition().getX() == target.getX()
			&& bot.blockPosition().getZ() == target.getZ()
			&& Math.abs(bot.blockPosition().getY() - target.getY()) <= 1;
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
	public static String preflight(AIBrainPlayer bot, BlockPos a, BlockPos b, Item item, boolean hollow,
			String doorSide) {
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
		// Only an actual point inside this box can be one of its wall cells.
		// shellCell() tests the six planes, so without the inside() guard a bot
		// six blocks away was reported as "standing in a wall cell" whenever it
		// shared just one coordinate with a plane (measured 2026-12-06: box
		// 90..92 × 130..132 × -38..-36 refused for feet 96 131 -32).
		boolean feetIn = inside(feet, minX, maxX, minY, maxY, minZ, maxZ);
		boolean headIn = inside(feet.above(), minX, maxX, minY, maxY, minZ, maxZ);
		if ((feetIn && shellCell(feet.getX(), feet.getY(), feet.getZ(),
				minX, maxX, minY, maxY, minZ, maxZ, hollow, doorSide))
			|| (headIn && shellCell(feet.above().getX(), feet.above().getY(), feet.above().getZ(),
				minX, maxX, minY, maxY, minZ, maxZ, hollow, doorSide))) {
			return "you are standing in a wall cell (feet " + feet.toShortString()
				+ "); step one block aside so the shell has no hole there, e.g. move_to "
				+ (maxX + 2) + " " + feet.getY() + " " + feet.getZ();
		}
		for (int x = minX; x <= maxX; x++) {
			for (int z = minZ; z <= maxZ; z++) {
				BlockPos above = new BlockPos(x, maxY + 1, z);
				BlockState state = bot.level().getBlockState(above);
				if (!state.isAir() && !state.canBeReplaced()) {
					return "the site is covered: " + above.toShortString() + " above the roof would be "
						+ net.minecraft.core.registries.BuiltInRegistries.BLOCK.getKey(state.getBlock())
						+ ", so the box would sit inside the terrain"
						+ suggestBuildSite(bot, minX, maxX, minY, maxY, minZ, maxZ);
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
					if (isDoor(x, y, z, minX, maxX, minY, maxY, minZ, maxZ, doorSide)) {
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

	/**
	 * Concrete alternative site for a refused box: same footprint, same y range,
	 * shifted by at most 8 blocks, with open sky above the roof and a stand spot
	 * beside the base that the navigator can actually reach from the bot.
	 *
	 * Measured 2026-12-06: "pick a spot with open sky (raise y1 or move away
	 * from the slope)" left the model guessing and the next run failed the same
	 * way, so a refusal now names one coordinate pair it can feed back in.
	 */
	private static String suggestBuildSite(AIBrainPlayer bot, int minX, int maxX, int minY, int maxY,
			int minZ, int maxZ) {
		int width = maxX - minX;
		int depth = maxZ - minZ;
		BlockPos feet = bot.blockPosition();
		for (int radius = 1; radius <= 8; radius++) {
			for (int dx = -radius; dx <= radius; dx++) {
				for (int dz = -radius; dz <= radius; dz++) {
					if (Math.max(Math.abs(dx), Math.abs(dz)) != radius) {
						continue;
					}
					int sx = minX + dx;
					int sz = minZ + dz;
					if (feet.getX() >= sx && feet.getX() <= sx + width
						&& feet.getY() >= minY && feet.getY() <= maxY
						&& feet.getZ() >= sz && feet.getZ() <= sz + depth) {
						continue;
					}
					boolean sky = true;
					for (int x = sx; x <= sx + width && sky; x++) {
						for (int z = sz; z <= sz + depth; z++) {
							BlockState state = bot.level().getBlockState(new BlockPos(x, maxY + 1, z));
							if (!state.isAir() && !state.canBeReplaced()) {
								sky = false;
								break;
							}
						}
					}
					if (!sky) {
						continue;
					}
					BlockPos stand = MineBlockTask.findStandSpot(bot.level(), new BlockPos(sx, minY, sz));
					if (stand == null
						|| Math.abs(stand.getX() - feet.getX()) > 8
						|| Math.abs(stand.getZ() - feet.getZ()) > 8) {
						continue;
					}
					if (Navigator.findPath(bot.level(), feet, stand) == null) {
						continue;
					}
					return " — try the same box at " + sx + " " + minY + " " + sz + " .. "
						+ (sx + width) + " " + maxY + " " + (sz + depth)
						+ " instead (open sky over the roof, stand spot " + stand.toShortString()
						+ " reachable from here)";
				}
			}
		}
		return " — no shifted site with open sky was reachable within 8 blocks;"
			+ " move to open ground first, then call build_box again";
	}

	/**
	 * The shell cell in the bot's own column can never be filled: vanilla refuses
	 * to place a block into an entity. Standing *inside* a hollow box is fine as
	 * long as feet and head are interior cells — that is exactly how a player
	 * builds a hut, and building from inside is the only way to reach the roof
	 * centre. Walking out is only needed when the bot occupies a shell cell.
	 */
	private boolean standsInBox(BlockPos feet) {
		return allPositions.contains(feet) || allPositions.contains(feet.above());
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
		StringBuilder note = new StringBuilder();
		if (!unreachable.isEmpty()) {
			note.append(" · unreachable (no stand spot): ").append(firstGaps(unreachable))
				.append(" — set these yourself with place_block from an adjacent cell");
		}
		if (!unplaced.isEmpty()) {
			note.append(" · not placed (no supporting face): ").append(firstGaps(unplaced))
				.append(" — attach them to a neighbouring block, not into open air");
		}
		reason = (failed
			? message + " · " + gaps.size() + " gap(s) left: " + firstGaps(gaps)
			: message) + note;
		result = "{\"ok\":" + !failed + ",\"placed\":" + placed + ",\"skipped\":" + skipped
			+ ",\"gaps\":" + gaps.size() + ",\"gapPositions\":\"" + firstGaps(gaps)
			+ "\",\"blockedBySelf\":" + blockedSelf + ",\"entered\":" + entered
			+ ",\"bot_cell\":\"" + bot.blockPosition().toShortString() + "\",\"box\":\"" + label
			+ "\",\"unreachable\":\"" + firstGaps(unreachable)
			+ "\",\"unplaced\":\"" + firstGaps(unplaced)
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
