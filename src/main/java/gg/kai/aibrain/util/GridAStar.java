package gg.kai.aibrain.util;

import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.PriorityQueue;

/**
 * Loader-independent A* over a 3D block grid.
 *
 * <p>Keeping the search free of Minecraft types makes the pathfinder unit
 * testable without starting a game, which is where most pathfinding bugs
 * actually live (corner cutting, step costs, goal radius, node budget).</p>
 */
public final class GridAStar {
	public interface World {
		boolean inBounds(int x, int y, int z);

		/**
		 * Cost of moving from one node to an adjacent one, or a negative value
		 * when the move is impossible. The minimum legal cost must be 1.0 so
		 * the euclidean heuristic stays admissible.
		 */
		double enterCost(int fromX, int fromY, int fromZ, int x, int y, int z);
	}

	public record Node(int x, int y, int z) {
	}

	private record Open(Node node, double f) {
	}

	private GridAStar() {
	}

	public static List<Node> find(World world, Node start, Node goal, int maxNodes, int goalRadius) {
		return search(world, start, goal, maxNodes, goalRadius).path();
	}

	/**
	 * Search result: the path ({@code null} when none), how many nodes were
	 * expanded, and whether the node budget ran out.
	 *
	 * <p>Without the last two fields a caller cannot tell "nothing leads there"
	 * from "I stopped looking": both were a bare {@code null}, so every
	 * failure read the same and the agent retried the same unreachable goal.
	 * Measured 2026-12-07 08:13–08:18: 20 × {@code no path from … to …} in
	 * five minutes, one of them a one-block move, without a single hint which
	 * of the two it was.</p>
	 */
	public record Outcome(List<Node> path, int expanded, boolean exhausted) {
	}

	/** Like {@link #find}, but says whether the budget or the terrain stopped the search. */
	public static Outcome search(World world, Node start, Node goal, int maxNodes, int goalRadius) {
		if (!world.inBounds(start.x(), start.y(), start.z())
			|| !world.inBounds(goal.x(), goal.y(), goal.z())) {
			return new Outcome(null, 0, false);
		}

		PriorityQueue<Open> open = new PriorityQueue<>((a, b) -> Double.compare(a.f(), b.f()));
		Map<Node, Double> best = new HashMap<>();
		Map<Node, Node> parent = new HashMap<>();

		best.put(start, 0.0);
		open.add(new Open(start, heuristic(start, goal)));

		int expanded = 0;
		while (!open.isEmpty()) {
			Node current = open.poll().node();
			if (isGoal(current, goal, goalRadius)) {
				return new Outcome(reconstruct(parent, current), expanded, false);
			}
			if (expanded >= maxNodes) {
				return new Outcome(null, expanded, true);
			}
			expanded++;

			double currentCost = best.getOrDefault(current, Double.MAX_VALUE);
			for (int dy = -1; dy <= 1; dy++) {
				for (int dx = -1; dx <= 1; dx++) {
					for (int dz = -1; dz <= 1; dz++) {
						if (dx == 0 && dy == 0 && dz == 0) {
							continue;
						}
						int nx = current.x() + dx;
						int ny = current.y() + dy;
						int nz = current.z() + dz;
						if (!world.inBounds(nx, ny, nz)) {
							continue;
						}
						double step = world.enterCost(current.x(), current.y(), current.z(), nx, ny, nz);
						if (step < 0.0) {
							continue;
						}
						Node next = new Node(nx, ny, nz);
						double tentative = currentCost + step;
						Double known = best.get(next);
						if (known == null || tentative < known - 1.0e-9) {
							best.put(next, tentative);
							parent.put(next, current);
							open.add(new Open(next, tentative + heuristic(next, goal)));
						}
					}
				}
			}
		}
		return new Outcome(null, expanded, false);
	}

	public static double heuristic(Node a, Node b) {
		double dx = a.x() - b.x();
		double dy = a.y() - b.y();
		double dz = a.z() - b.z();
		return Math.sqrt(dx * dx + dy * dy + dz * dz);
	}

	private static boolean isGoal(Node node, Node goal, int radius) {
		return Math.abs(node.x() - goal.x()) <= radius
			&& Math.abs(node.y() - goal.y()) <= radius
			&& Math.abs(node.z() - goal.z()) <= radius;
	}

	private static List<Node> reconstruct(Map<Node, Node> parent, Node end) {
		List<Node> path = new ArrayList<>();
		Node current = end;
		path.add(current);
		while (parent.containsKey(current)) {
			current = parent.get(current);
			path.add(current);
		}
		Collections.reverse(path);
		return path;
	}
}
