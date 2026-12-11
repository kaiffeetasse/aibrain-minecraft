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

import net.minecraft.client.player.LocalPlayer;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.world.level.Level;

/**
 * Small A* walker over the client's own chunk data.
 *
 * <p>Nodes are feet positions. A node is walkable when the block itself and the
 * one above are passable and the block below carries the player. Neighbours are
 * the four horizontal directions, each with an optional step up or drop. A
 * same-height neighbour whose feet or head block is solid but breakable is also
 * reachable by digging; that edge costs {@code 1 + sum of break costs}.</p>
 *
 * <p>Every edge must be executable by a 0.6 x 1.8 player: a step up needs the block
 * above the start's head free for the jump (or digs it first when it is breakable), and a drop first moves the body into the
 * neighbour column at the start height, so feet and head there must be free or are
 * dug free (both blocks are at most one above the feet) before the fall.</p>
 */
final class Pathfinder {
	private static final int MAX_NODES = 12000;
	// F-038: the tunnel approach at 701/-435 is a clear 1-wide shaft (air y57..y62,
	// solid floor at y56) — the "staircase" cells have no support blocks, so the way
	// down is a 4-block fall. Three was too shallow and left the tunnel unreachable.
	private static final int MAX_DROP = 4;
	private static final List<BlockPos> NO_DIG = List.of();

	/** One path node: where the feet go, and which blocks to break first (head, then feet). */
	record Step(BlockPos feet, List<BlockPos> dig) {
	}

	private Pathfinder() {
	}

	static List<Step> find(Level level, LocalPlayer player, BlockPos start, BlockPos goal, int maxDistance) {
		return find(Terrain.of(level, player), start, goal, maxDistance);
	}

	/**
	 * Path from {@code start} to {@code goal}, both included, or null.
	 *
	 * <p>A walkable goal must be reached exactly. A goal inside a block (a trunk,
	 * an ore) is moved to the nearest walkable node, and the search also ends on
	 * any node next to the requested block, so the planner never digs into it.</p>
	 */
	static List<Step> find(Terrain terrain, BlockPos start, BlockPos goal, int maxDistance) {
		if (!walkable(terrain, start)) {
			if (walkable(terrain, start.above())) {
				start = start.above();
			} else if (walkable(terrain, start.below())) {
				start = start.below();
			}
		}
		BlockPos requested = goal;
		boolean goalInBlock = !walkable(terrain, goal);
		if (goalInBlock) {
			BlockPos nearby = nearestWalkable(terrain, goal, 4);
			if (nearby != null) {
				goal = nearby;
			}
		}
		if (start.distManhattan(goal) > maxDistance) {
			return null;
		}
		PriorityQueue<Node> open = new PriorityQueue<>(Comparator.comparingDouble(n -> n.score));
		Map<BlockPos, Step> reachedBy = new HashMap<>();
		Map<BlockPos, BlockPos> cameFrom = new HashMap<>();
		Map<BlockPos, Double> cost = new HashMap<>();
		Set<BlockPos> closed = new HashSet<>();

		reachedBy.put(start, new Step(start, NO_DIG));
		cost.put(start, 0.0);
		open.add(new Node(start, start.distManhattan(goal)));
		BlockPos fallback = null;
		int expanded = 0;

		while (!open.isEmpty() && expanded++ < MAX_NODES) {
			Node current = open.poll();
			if (closed.contains(current.pos)) {
				continue;
			}
			if (current.pos.equals(goal) || (goalInBlock && current.pos.distManhattan(requested) <= 1)) {
				return rebuild(reachedBy, cameFrom, current.pos);
			}
			if (fallback == null && current.pos.distManhattan(goal) <= 1) {
				fallback = current.pos;
			}
			closed.add(current.pos);

			for (Step next : neighbours(terrain, current.pos)) {
				if (closed.contains(next.feet())) {
					continue;
				}
				double nextCost = cost.get(current.pos) + terrain.enterCost(next.feet())
					+ digCost(terrain, next.dig());
				if (nextCost >= cost.getOrDefault(next.feet(), Double.MAX_VALUE)) {
					continue;
				}
				cost.put(next.feet(), nextCost);
				cameFrom.put(next.feet(), current.pos);
				reachedBy.put(next.feet(), next);
				open.add(new Node(next.feet(), nextCost + next.feet().distManhattan(goal)));
			}
		}
		// Goal itself unreachable (or search budget spent): settle for a node next to it.
		return fallback == null ? null : rebuild(reachedBy, cameFrom, fallback);
	}

	private static double digCost(Terrain terrain, List<BlockPos> dig) {
		double sum = 0.0;
		for (BlockPos pos : dig) {
			sum += terrain.breakCost(pos);
		}
		return sum;
	}

	private static List<Step> rebuild(Map<BlockPos, Step> reachedBy, Map<BlockPos, BlockPos> cameFrom, BlockPos end) {
		List<Step> path = new ArrayList<>();
		BlockPos cursor = end;
		path.add(reachedBy.get(cursor));
		while (cameFrom.containsKey(cursor)) {
			cursor = cameFrom.get(cursor);
			path.add(reachedBy.get(cursor));
		}
		Collections.reverse(path);
		return path;
	}

	private static List<Step> neighbours(Terrain terrain, BlockPos pos) {
		List<Step> result = new ArrayList<>(8);
		for (Direction direction : Direction.Plane.HORIZONTAL) {
			BlockPos side = pos.relative(direction);
			if (walkable(terrain, side)) {
				result.add(new Step(side, NO_DIG));
				continue;
			}
			List<BlockPos> dig = digThrough(terrain, side);
			if (dig != null) {
				result.add(new Step(side, dig));
			}
			// Step up: the jump lifts the head into the block above the start, so it must be
			// free or dug free first (low leaves in a forest).
			BlockPos up = side.above();
			if (walkable(terrain, up)) {
				BlockPos headroom = pos.above(2);
				if (terrain.passable(headroom)) {
					result.add(new Step(up, NO_DIG));
					continue;
				}
				if (terrain.breakCost(headroom) >= 0) {
					result.add(new Step(up, List.of(headroom)));
					continue;
				}
			}
			// Drop: the body first moves into the side column at the current height (feet and
			// head there must be free, or dug free from here), then falls onto a walkable node.
			List<BlockPos> clear = clearance(terrain, side);
			if (clear == null) {
				continue;
			}
			for (int drop = 1; drop <= MAX_DROP; drop++) {
				BlockPos down = side.below(drop);
				if (walkable(terrain, down)) {
					result.add(new Step(down, clear));
					break;
				}
				if (!terrain.passable(down)) {
					break;
				}
			}
		}
		return result;
	}

	/**
	 * Solid blocks to break (head first, then feet) so the body fits at {@code feet},
	 * an empty list when it already fits, or null when a block there must not be broken.
	 */
	private static List<BlockPos> clearance(Terrain terrain, BlockPos feet) {
		List<BlockPos> dig = new ArrayList<>(2);
		for (BlockPos block : List.of(feet.above(), feet)) {
			if (terrain.passable(block)) {
				continue;
			}
			if (terrain.breakCost(block) < 0) {
				return null;
			}
			dig.add(block);
		}
		return dig.isEmpty() ? NO_DIG : List.copyOf(dig);
	}

	/**
	 * Blocks to break so the player can stand at {@code feet} (head first, then feet),
	 * or null when the spot has no floor or holds a block that must not be broken.
	 */
	private static List<BlockPos> digThrough(Terrain terrain, BlockPos feet) {
		if (!terrain.supported(feet.below())) {
			return null;
		}
		List<BlockPos> dig = clearance(terrain, feet);
		return dig == null || dig.isEmpty() ? null : dig;
	}

	static boolean walkable(Level level, BlockPos pos) {
		return walkable(Terrain.of(level, null), pos);
	}

	static boolean walkable(Terrain terrain, BlockPos pos) {
		return (terrain.passable(pos) && terrain.passable(pos.above()) && terrain.supported(pos.below()))
			|| terrain.swimmable(pos);
	}

	/** Spiral search for the closest standable node around {@code center}. */
	static BlockPos nearestWalkable(Level level, BlockPos center, int radius) {
		return nearestWalkable(Terrain.of(level, null), center, radius);
	}

	static BlockPos nearestWalkable(Terrain terrain, BlockPos center, int radius) {
		for (int r = 0; r <= radius; r++) {
			for (int dx = -r; dx <= r; dx++) {
				for (int dz = -r; dz <= r; dz++) {
					if (Math.max(Math.abs(dx), Math.abs(dz)) != r) {
						continue;
					}
					for (int dy = 1; dy >= -2; dy--) {
						BlockPos candidate = center.offset(dx, dy, dz);
						if (walkable(terrain, candidate)) {
							return candidate;
						}
					}
				}
			}
		}
		return null;
	}

	/**
	 * F-008: nächster **trockener** Standplatz. {@link #nearestWalkable} würde im
	 * Wasser die eigene Wasserzelle zurückgeben — beim Uferwechsel wäre das Ziel
	 * die Pfütze selbst und der Bot schwimmt im Kreis.
	 */
	static BlockPos nearestDry(Terrain terrain, BlockPos center, int radius) {
		for (int r = 0; r <= radius; r++) {
			for (int dx = -r; dx <= r; dx++) {
				for (int dz = -r; dz <= r; dz++) {
					if (Math.max(Math.abs(dx), Math.abs(dz)) != r) {
						continue;
					}
					for (int dy = 1; dy >= -2; dy--) {
						BlockPos candidate = center.offset(dx, dy, dz);
						if (terrain.passable(candidate) && terrain.passable(candidate.above())
							&& terrain.supported(candidate.below())) {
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
