package gg.kai.connector;

import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.PriorityQueue;
import java.util.Set;

import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.phys.shapes.VoxelShape;

/**
 * Small A* walker over the client's own chunk data.
 *
 * <p>Nodes are feet positions. A node is walkable when the block itself and the
 * one above are passable and the block below carries the player. Neighbours are
 * the four horizontal directions, each with an optional step up or drop.</p>
 */
final class Pathfinder {
	private static final int MAX_NODES = 12000;
	private static final int MAX_DROP = 3;

	private Pathfinder() {
	}

	static List<BlockPos> find(Level level, BlockPos start, BlockPos goal, int maxDistance) {
		if (!walkable(level, start)) {
			if (walkable(level, start.above())) {
				start = start.above();
			} else if (walkable(level, start.below())) {
				start = start.below();
			}
		}
		if (!walkable(level, goal)) {
			BlockPos nearby = nearestWalkable(level, goal, 4);
			if (nearby != null) {
				goal = nearby;
			}
		}
		if (start.distManhattan(goal) > maxDistance) {
			return null;
		}
		PriorityQueue<Node> open = new PriorityQueue<>(Comparator.comparingDouble(n -> n.score));
		Map<BlockPos, BlockPos> cameFrom = new HashMap<>();
		Map<BlockPos, Double> cost = new HashMap<>();
		Set<BlockPos> closed = new HashSet<>();

		cost.put(start, 0.0);
		open.add(new Node(start, start.distManhattan(goal)));
		int expanded = 0;

		while (!open.isEmpty() && expanded++ < MAX_NODES) {
			Node current = open.poll();
			if (closed.contains(current.pos)) {
				continue;
			}
			if (current.pos.equals(goal) || current.pos.distManhattan(goal) <= 1) {
				return rebuild(cameFrom, current.pos);
			}
			closed.add(current.pos);

			for (BlockPos next : neighbours(level, current.pos)) {
				if (closed.contains(next)) {
					continue;
				}
				double nextCost = cost.getOrDefault(current.pos, Double.MAX_VALUE) + 1.0;
				if (nextCost >= cost.getOrDefault(next, Double.MAX_VALUE)) {
					continue;
				}
				cost.put(next, nextCost);
				cameFrom.put(next, current.pos);
				open.add(new Node(next, nextCost + next.distManhattan(goal)));
			}
		}
		return null;
	}

	private static List<BlockPos> rebuild(Map<BlockPos, BlockPos> cameFrom, BlockPos end) {
		List<BlockPos> path = new ArrayList<>();
		BlockPos cursor = end;
		path.add(cursor);
		while (cameFrom.containsKey(cursor)) {
			cursor = cameFrom.get(cursor);
			path.add(cursor);
		}
		Collections.reverse(path);
		return path;
	}

	private static List<BlockPos> neighbours(Level level, BlockPos pos) {
		List<BlockPos> result = new ArrayList<>(8);
		for (Direction direction : Direction.Plane.HORIZONTAL) {
			BlockPos side = pos.relative(direction);
			if (walkable(level, side)) {
				result.add(side);
				continue;
			}
			BlockPos up = side.above();
			if (walkable(level, up)) {
				result.add(up);
				continue;
			}
			for (int drop = 1; drop <= MAX_DROP; drop++) {
				BlockPos down = side.below(drop);
				if (walkable(level, down)) {
					result.add(down);
					break;
				}
				if (!passable(level, down)) {
					break;
				}
			}
		}
		return result;
	}

	static boolean walkable(Level level, BlockPos pos) {
		return passable(level, pos) && passable(level, pos.above()) && supported(level, pos.below());
	}

	private static boolean supported(Level level, BlockPos pos) {
		BlockState state = level.getBlockState(pos);
		VoxelShape shape = state.getCollisionShape(level, pos);
		return !shape.isEmpty() || !state.getFluidState().isEmpty();
	}

	static boolean passable(Level level, BlockPos pos) {
		// Water and lava have no collision shape, so this treats both as passable.
		// Lava is a hazard the planner does not model yet.
		return level.getBlockState(pos).getCollisionShape(level, pos).isEmpty();
	}


	/** Spiral search for the closest standable node around {@code center}. */
	static BlockPos nearestWalkable(Level level, BlockPos center, int radius) {
		for (int r = 0; r <= radius; r++) {
			for (int dx = -r; dx <= r; dx++) {
				for (int dz = -r; dz <= r; dz++) {
					if (Math.max(Math.abs(dx), Math.abs(dz)) != r) {
						continue;
					}
					for (int dy = 1; dy >= -2; dy--) {
						BlockPos candidate = center.offset(dx, dy, dz);
						if (walkable(level, candidate)) {
							return candidate;
						}
					}
				}
			}
		}
		return null;
	}

	private record Node(BlockPos pos, double score) {
	}
}
