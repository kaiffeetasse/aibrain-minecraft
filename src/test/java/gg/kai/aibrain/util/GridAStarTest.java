package gg.kai.aibrain.util;

import org.junit.jupiter.api.Test;

import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

class GridAStarTest {

	/** Flat walkable plateau with optional blocked columns. */
	private static GridAStar.World flat(int size, java.util.Set<GridAStar.Node> blocked) {
		return new GridAStar.World() {
			@Override
			public boolean inBounds(int x, int y, int z) {
				return x >= 0 && z >= 0 && x < size && z < size && y >= 0 && y < 3;
			}

			@Override
			public double enterCost(int fromX, int fromY, int fromZ, int x, int y, int z) {
				if (y != 0) {
					return -1;
				}
				if (blocked.contains(new GridAStar.Node(x, y, z))) {
					return -1;
				}
				return (x != fromX && z != fromZ) ? 1.4142135623730951 : 1.0;
			}
		};
	}

	@Test
	void straightPathHasExpectedLength() {
		GridAStar.World world = flat(10, java.util.Set.of());
		List<GridAStar.Node> path = GridAStar.find(world, new GridAStar.Node(0, 0, 0), new GridAStar.Node(5, 0, 0), 500, 0);
		assertNotNull(path);
		assertEquals(6, path.size(), "start plus five steps");
		assertEquals(new GridAStar.Node(0, 0, 0), path.getFirst());
		assertEquals(new GridAStar.Node(5, 0, 0), path.getLast());
		for (int i = 1; i < path.size(); i++) {
			GridAStar.Node previous = path.get(i - 1);
			GridAStar.Node current = path.get(i);
			assertTrue(Math.abs(current.x() - previous.x()) <= 1);
			assertTrue(Math.abs(current.z() - previous.z()) <= 1);
		}
	}

	@Test
	void findsDetourAroundWall() {
		java.util.Set<GridAStar.Node> blocked = new java.util.HashSet<>();
		for (int z = 0; z < 4; z++) {
			blocked.add(new GridAStar.Node(2, 0, z));
		}
		GridAStar.World world = flat(6, blocked);
		List<GridAStar.Node> path = GridAStar.find(world, new GridAStar.Node(0, 0, 0), new GridAStar.Node(4, 0, 0), 500, 0);
		assertNotNull(path, "there is a gap at z=4");
		assertTrue(path.size() > 5, "detour must be longer than the straight line");
		for (GridAStar.Node node : path) {
			assertTrue(!blocked.contains(node), "path must not enter wall blocks");
		}
	}

	@Test
	void returnsNullWhenTargetIsEnclosed() {
		java.util.Set<GridAStar.Node> blocked = new java.util.HashSet<>();
		blocked.add(new GridAStar.Node(1, 0, 0));
		blocked.add(new GridAStar.Node(0, 0, 1));
		blocked.add(new GridAStar.Node(1, 0, 1));
		GridAStar.World world = flat(5, blocked);
		assertNull(GridAStar.find(world, new GridAStar.Node(0, 0, 0), new GridAStar.Node(4, 0, 4), 500, 0));
	}

	@Test
	void nodeBudgetIsHonoured() {
		GridAStar.World world = flat(200, java.util.Set.of());
		assertNull(GridAStar.find(world, new GridAStar.Node(0, 0, 0), new GridAStar.Node(199, 0, 199), 50, 0),
			"a tiny budget must fail instead of hanging");
	}

	@Test
	void searchNamesTheUsedUpBudget() {
		GridAStar.World world = flat(200, java.util.Set.of());
		GridAStar.Outcome outcome = GridAStar.search(world, new GridAStar.Node(0, 0, 0),
			new GridAStar.Node(199, 0, 199), 50, 0);
		assertNull(outcome.path());
		assertTrue(outcome.exhausted(), "a tiny budget is an exhausted search, not a blocked goal");
		assertEquals(50, outcome.expanded());
	}

	@Test
	void searchSeparatesBlockedTerrainFromBudget() {
		java.util.Set<GridAStar.Node> blocked = new java.util.HashSet<>();
		for (int z = 0; z < 5; z++) {
			for (int x = 0; x < 5; x++) {
				blocked.add(new GridAStar.Node(x, 0, z));
			}
		}
		GridAStar.Outcome outcome = GridAStar.search(flat(5, blocked), new GridAStar.Node(0, 0, 0),
			new GridAStar.Node(4, 0, 4), 500, 0);
		assertNull(outcome.path());
		assertTrue(!outcome.exhausted(), "nothing is reachable, but the budget was not the limit");
	}

	@Test
	void goalRadiusAcceptsNearbyNode() {
		GridAStar.World world = flat(20, java.util.Set.of());
		List<GridAStar.Node> path = GridAStar.find(world, new GridAStar.Node(0, 0, 0), new GridAStar.Node(10, 0, 10), 500, 2);
		assertNotNull(path);
		GridAStar.Node end = path.getLast();
		assertTrue(Math.abs(end.x() - 10) <= 2 && Math.abs(end.z() - 10) <= 2);
	}
}
