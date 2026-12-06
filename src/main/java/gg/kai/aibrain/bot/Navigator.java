package gg.kai.aibrain.bot;

import net.minecraft.core.BlockPos;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.phys.Vec3;

import java.util.ArrayList;
import java.util.List;

import gg.kai.aibrain.util.GridAStar;

/**
 * Adapts the loader-independent {@link GridAStar} to a Minecraft level.
 *
 * <p>Movement rules a player would follow: walk on solid ground, step up one
 * block, drop up to three blocks, never walk into lava, fire or cactus, and do
 * not cut diagonal corners through solid blocks.</p>
 *
 * <p>With digging allowed, a same-height axis-aligned neighbour whose feet or
 * head block is solid but breakable is also reachable; that edge costs
 * {@code 1 + sum of break costs}. Digging never happens diagonally, on a step
 * up or on a drop.</p>
 */
public final class Navigator {
	public static final int MAX_RANGE = 128;
	private static final int DEFAULT_NODES = 6000;
	private static final List<BlockPos> NO_DIG = List.of();

	/** One path node: where the feet go, and which blocks to break first (head, then feet). */
	public record Step(BlockPos feet, List<BlockPos> dig) {
		public Vec3 waypoint() {
			return new Vec3(feet.getX() + 0.5, feet.getY(), feet.getZ() + 0.5);
		}
	}

	private Navigator() {
	}

	/** Walk-only path (never digs); BuildBoxTask and AttackTask rely on that. */
	public static List<Vec3> findPath(ServerLevel level, BlockPos start, BlockPos goal) {
		return findPath(level, start, goal, DEFAULT_NODES);
	}

	public static List<Vec3> findPath(ServerLevel level, BlockPos start, BlockPos goal, int maxNodes) {
		List<Step> steps = plan(NavTerrain.of(level, null), start, goal, maxNodes, false);
		if (steps == null) {
			return null;
		}
		List<Vec3> path = new ArrayList<>(steps.size());
		for (Step step : steps) {
			path.add(step.waypoint());
		}
		return path;
	}

	/** Path that may dig through blocks the bot can break. */
	public static List<Step> findRoute(ServerLevel level, AIBrainPlayer bot, BlockPos start, BlockPos goal) {
		return plan(NavTerrain.of(level, bot), start, goal, DEFAULT_NODES, true);
	}

	/**
	 * Path from {@code start} to {@code goal}, both included, or null.
	 *
	 * <p>{@link GridAStar} only sees edge costs. The dig lists are rebuilt after
	 * the search from each consecutive node pair with the same rules the cost
	 * used, so the returned steps always match the edges A* chose.</p>
	 */
	public static List<Step> plan(NavTerrain terrain, BlockPos start, BlockPos goal, int maxNodes, boolean allowDig) {
		if (start.distSqr(goal) > (long) MAX_RANGE * MAX_RANGE) {
			return null;
		}
		Rules rules = new Rules(terrain, allowDig);
		List<GridAStar.Node> nodes = GridAStar.find(
			rules,
			new GridAStar.Node(start.getX(), start.getY(), start.getZ()),
			new GridAStar.Node(goal.getX(), goal.getY(), goal.getZ()),
			maxNodes,
			// Radius 1 treated every cell within a 3x3x3 cube around the goal as
			// reached, so move_to to an adjacent block returned a one-node path
			// and the bot "arrived" without moving. Paths must end on the goal
			// itself; an unreachable goal has to fail loudly instead.
			0
		);
		if (nodes == null || nodes.isEmpty()) {
			return null;
		}
		List<Step> steps = new ArrayList<>(nodes.size());
		BlockPos previous = null;
		for (GridAStar.Node node : nodes) {
			BlockPos feet = new BlockPos(node.x(), node.y(), node.z());
			List<BlockPos> dig = NO_DIG;
			if (previous != null && rules.walkCost(previous, feet) < 0.0) {
				dig = rules.digThrough(previous, feet);
				if (dig == null) {
					// Cannot happen: A* only follows edges with a legal cost.
					throw new IllegalStateException("edge " + previous + " -> " + feet + " has no legal move");
				}
			}
			steps.add(new Step(feet, dig));
			previous = feet;
		}
		return steps;
	}

	private record Rules(NavTerrain t, boolean allowDig) implements GridAStar.World {
		@Override
		public boolean inBounds(int x, int y, int z) {
			return t.inBounds(new BlockPos(x, y, z));
		}

		@Override
		public double enterCost(int fromX, int fromY, int fromZ, int x, int y, int z) {
			BlockPos from = new BlockPos(fromX, fromY, fromZ);
			BlockPos to = new BlockPos(x, y, z);
			double walk = walkCost(from, to);
			if (walk >= 0.0 || !allowDig) {
				return walk;
			}
			List<BlockPos> dig = digThrough(from, to);
			if (dig == null) {
				return -1;
			}
			double cost = 1.0;
			for (BlockPos block : dig) {
				cost += t.breakCost(block);
			}
			return cost;
		}

		/** The walk-only edge cost, unchanged from before digging existed. */
		double walkCost(BlockPos from, BlockPos to) {
			int x = to.getX();
			int y = to.getY();
			int z = to.getZ();
			int fromX = from.getX();
			int fromY = from.getY();
			int fromZ = from.getZ();
			int dy = y - fromY;

			if (isDangerous(to) || isDangerous(to.above())) {
				return -1;
			}
			if (dy < -1) {
				return -1;
			}

			boolean standable = isStandable(to);
			double extra = 0.0;
			if (!standable) {
				double fall = fallCost(to);
				if (fall < 0.0) {
					return -1;
				}
				extra += fall;
			}
			// Stepping up requires solid footing on the source block.
			if (dy > 0 && !isStandable(from)) {
				return -1;
			}
			if (x != fromX && z != fromZ) {
				if (!isPassable(new BlockPos(x, y, fromZ)) || !isPassable(new BlockPos(fromX, y, z))) {
					return -1;
				}
				extra += 0.41421356;
			}
			if (dy > 0) {
				extra += 1.2;
			}
			if (isWater(to)) {
				extra += 1.0;
			}
			return 1.0 + extra;
		}

		/**
		 * Blocks to break so the bot can step from {@code from} to {@code to}
		 * (head first, then feet), or null when that is not a legal dig edge:
		 * not a same-height axis neighbour, no floor under either cell, a
		 * dangerous cell, or a block that must not be broken.
		 */
		List<BlockPos> digThrough(BlockPos from, BlockPos to) {
			if (to.getY() != from.getY() || from.distManhattan(to) != 1) {
				return null;
			}
			// The source must have a floor: never dig from a mid-air (falling) node.
			if (!t.solid(from.below()) || !t.solid(to.below())) {
				return null;
			}
			if (isDangerous(to) || isDangerous(to.above())) {
				return null;
			}
			List<BlockPos> dig = new ArrayList<>(2);
			for (BlockPos block : List.of(to.above(), to)) {
				if (t.passable(block)) {
					continue;
				}
				if (t.breakCost(block) < 0) {
					return null;
				}
				dig.add(block);
			}
			return dig.isEmpty() ? null : List.copyOf(dig);
		}

		private boolean isPassable(BlockPos pos) {
			return t.passable(pos);
		}

		/** Two blocks of clearance and solid ground (or water) underneath. */
		private boolean isStandable(BlockPos pos) {
			if (!isPassable(pos) || !isPassable(pos.above())) {
				return false;
			}
			return t.solid(pos.below()) || isWater(pos);
		}

		/** Cost of dropping down to a landing spot within three blocks, or -1. */
		private double fallCost(BlockPos pos) {
			if (!isPassable(pos) || !isPassable(pos.above())) {
				return -1.0;
			}
			for (int depth = 1; depth <= 3; depth++) {
				BlockPos below = pos.below(depth);
				for (int k = 1; k < depth; k++) {
					if (!isPassable(pos.below(k))) {
						return -1.0;
					}
				}
				if (t.solid(below)) {
					return 0.5 * depth;
				}
			}
			return -1.0;
		}

		private boolean isWater(BlockPos pos) {
			return t.water(pos);
		}

		private boolean isDangerous(BlockPos pos) {
			return t.dangerous(pos);
		}
	}
}
