package gg.kai.connector;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.HashMap;
import java.util.List;
import java.util.Map;

import net.minecraft.core.BlockPos;
import org.junit.jupiter.api.Test;

class PathfinderTest {
	private static final BlockPos START = new BlockPos(0, 1, 0);

	/**
	 * Corridor world: unbreakable ground at y=0 for x in [-2, 20] and |z| <= halfWidth,
	 * nothing outside it (so there is no detour around the corridor), plus extra solid
	 * blocks with their break cost.
	 */
	private static final class FakeTerrain implements Terrain {
		private final int halfWidth;
		private final Map<BlockPos, Double> blocks = new HashMap<>();
		private final java.util.Set<BlockPos> water = new java.util.HashSet<>();

		FakeTerrain(int halfWidth) {
			this.halfWidth = halfWidth;
		}

		FakeTerrain block(int x, int y, int z, double cost) {
			blocks.put(new BlockPos(x, y, z), cost);
			return this;
		}

		/** F-008: eine Wasserzelle (nicht begehbar im alten Sinn, aber schwimmbar). */
		FakeTerrain water(int x, int y, int z) {
			water.add(new BlockPos(x, y, z));
			return this;
		}

		@Override
		public boolean swimmable(BlockPos p) {
			return water.contains(p);
		}

		@Override
		public double enterCost(BlockPos p) {
			return swimmable(p) ? WATER_COST : 1.0;
		}

		/** A wall across the whole corridor at {@code x}, {@code height} blocks tall. */
		FakeTerrain wall(int x, int height, double cost) {
			for (int z = -halfWidth; z <= halfWidth; z++) {
				for (int y = 1; y <= height; y++) {
					block(x, y, z, cost);
				}
			}
			return this;
		}

		private boolean ground(BlockPos p) {
			return p.getY() == 0 && p.getX() >= -2 && p.getX() <= 20 && Math.abs(p.getZ()) <= halfWidth;
		}

		@Override
		public boolean passable(BlockPos p) {
			return !ground(p) && !blocks.containsKey(p) && !water.contains(p);
		}

		@Override
		public boolean supported(BlockPos p) {
			return !passable(p) && !water.contains(p);
		}

		@Override
		public double breakCost(BlockPos p) {
			if (ground(p) || water.contains(p)) {
				return -1.0;
			}
			return blocks.getOrDefault(p, 0.0);
		}
	}

	private static long digSteps(List<Pathfinder.Step> path) {
		return path.stream().filter(step -> !step.dig().isEmpty()).count();
	}

	@Test
	void straightLineNoDig() {
		BlockPos goal = new BlockPos(10, 1, 0);
		List<Pathfinder.Step> path = Pathfinder.find(new FakeTerrain(2), START, goal, 256);

		assertNotNull(path);
		assertEquals(11, path.size());
		assertEquals(START, path.get(0).feet());
		assertEquals(goal, path.get(path.size() - 1).feet());
		assertEquals(0, digSteps(path));
	}

	@Test
	void wallForcesDig() {
		FakeTerrain terrain = new FakeTerrain(2).wall(5, 3, 5.0);
		List<Pathfinder.Step> path = Pathfinder.find(terrain, START, new BlockPos(10, 1, 0), 256);

		assertNotNull(path);
		assertEquals(1, digSteps(path));
		Pathfinder.Step dig = path.stream().filter(step -> !step.dig().isEmpty()).findFirst().orElseThrow();
		BlockPos feet = dig.feet();
		assertEquals(5, feet.getX());
		assertEquals(1, feet.getY());
		assertEquals(List.of(feet.above(), feet), dig.dig(), "head block first, then feet block");
	}

	@Test
	void prefersDetourWhenCheap() {
		// Wall across the corridor with a gap two blocks to the side of the straight line.
		FakeTerrain terrain = new FakeTerrain(3).wall(5, 3, 5.0);
		terrain.blocks.remove(new BlockPos(5, 1, 2));
		terrain.blocks.remove(new BlockPos(5, 2, 2));
		List<Pathfinder.Step> path = Pathfinder.find(terrain, START, new BlockPos(10, 1, 0), 256);

		assertNotNull(path);
		assertEquals(0, digSteps(path));
		assertTrue(path.stream().anyMatch(step -> step.feet().equals(new BlockPos(5, 1, 2))));
	}

	@Test
	void unbreakableBlocksEndShortInsteadOfNoPath() {
		// F-183: unueberwindbare Wand -> ehrlicher Teilweg bis vor die Wand statt null.
		FakeTerrain terrain = new FakeTerrain(2).wall(5, 3, -1.0);
		List<Pathfinder.Step> path = Pathfinder.find(terrain, START, new BlockPos(10, 1, 0), 256);
		assertNotNull(path, "Teilweg bis an die Wand");
		assertTrue(path.stream().allMatch(step -> step.feet().getX() <= 4));
		assertEquals(new BlockPos(4, 1, 0), path.get(path.size() - 1).feet());
	}

	/**
	 * The cave edge from the 2026-12-06 live run (z=5 cut, RCON): a tunnel at y=69/70 ends at x=21,
	 * the next column x=22 is solid at 69/70 and hollow at 66..68, x=23 is hollow at 66/67 and
	 * x=24 is solid. At z=6, 22/23 are hollow at 66/67 and 22 also at 68. Everything else up to
	 * y=70 is breakable stone, y>=71 is open sky.
	 *
	 * <p>The RCON table stops at x=24. The goal 27,67,5 was a valid /goto target, so x=25..27
	 * is modelled as a 2-high pocket at y=67/68 on a stone floor.</p>
	 */
	private static final class CaveTerrain implements Terrain {
		private final java.util.Set<BlockPos> air = new java.util.HashSet<>();

		CaveTerrain() {
			for (int x = 13; x <= 21; x++) {
				air(x, 69, 5);
				air(x, 70, 5);
			}
			air(22, 68, 5);
			air(22, 67, 5);
			air(23, 67, 5);
			air(22, 66, 5);
			air(23, 66, 5);
			air(22, 68, 6);
			air(22, 67, 6);
			air(23, 67, 6);
			air(22, 66, 6);
			air(23, 66, 6);
			for (int x = 25; x <= 27; x++) {
				air(x, 67, 5);
				air(x, 68, 5);
			}
		}

		private void air(int x, int y, int z) {
			air.add(new BlockPos(x, y, z));
		}

		private static boolean inBox(BlockPos p) {
			return p.getX() >= 12 && p.getX() <= 28 && p.getZ() >= 2 && p.getZ() <= 8
				&& p.getY() >= 60 && p.getY() <= 70;
		}

		@Override
		public boolean passable(BlockPos p) {
			return !inBox(p) || air.contains(p);
		}

		@Override
		public boolean supported(BlockPos p) {
			return !passable(p);
		}

		@Override
		public double breakCost(BlockPos p) {
			return passable(p) ? 0.0 : 5.0;
		}
	}

	/**
	 * Replays {@code path} as a 0.6 x 1.8 player would and returns every transition the
	 * player cannot perform. Blocks dug earlier on the path count as air afterwards.
	 */
	private static List<String> unexecutable(Terrain terrain, List<Pathfinder.Step> path) {
		java.util.Set<BlockPos> dug = new java.util.HashSet<>();
		java.util.function.Predicate<BlockPos> free = p -> dug.contains(p) || terrain.passable(p);
		java.util.function.Predicate<BlockPos> floor = p -> !dug.contains(p) && terrain.supported(p);
		List<String> problems = new java.util.ArrayList<>();
		for (int i = 1; i < path.size(); i++) {
			BlockPos from = path.get(i - 1).feet();
			Pathfinder.Step step = path.get(i);
			BlockPos to = step.feet();
			String edge = i + ": " + from.toShortString() + " -> " + to.toShortString();
			int dx = Math.abs(to.getX() - from.getX());
			int dz = Math.abs(to.getZ() - from.getZ());
			if (dx + dz != 1) {
				problems.add(edge + ": not a single horizontal move"
					+ (dx == 0 && dz == 0 && to.getY() < from.getY() ? " (vertical shaft — forbidden)" : ""));
				continue;
			}
			for (BlockPos block : step.dig()) {
				boolean inReach = Math.abs(block.getX() - from.getX()) <= 1 && Math.abs(block.getZ() - from.getZ()) <= 1
					&& block.getY() >= from.getY() - 1 && block.getY() <= from.getY() + 2;
				if (!inReach) {
					problems.add(edge + ": dig " + block.toShortString() + " out of reach from the feet");
				}
				if (terrain.breakCost(block) < 0) {
					problems.add(edge + ": dig " + block.toShortString() + " is unbreakable");
				}
				dug.add(block);
			}
			int dy = to.getY() - from.getY();
			BlockPos sideAtStart = new BlockPos(to.getX(), from.getY(), to.getZ());
			if (dy == 1) {
				if (!free.test(from.above(2))) {
					problems.add(edge + ": step up without head room above the start");
				}
			} else if (dy < 0) {
				if (dy < -3) {
					problems.add(edge + ": drop of " + -dy + " is too deep");
				}
				if (!free.test(sideAtStart) || !free.test(sideAtStart.above())) {
					problems.add(edge + ": drop column is blocked at the start height (feet or head)");
				}
				for (int y = from.getY() - 1; y > to.getY(); y--) {
					if (!free.test(new BlockPos(to.getX(), y, to.getZ()))) {
						problems.add(edge + ": fall blocked at y=" + y);
					}
				}
			} else if (dy != 0) {
				problems.add(edge + ": height change " + dy + " is not walkable");
			}
			if (!free.test(to) || !free.test(to.above()) || !floor.test(to.below())) {
				problems.add(edge + ": target is not standable");
			}
		}
		return problems;
	}

	@Test
	void caveEdgeFromTunnel() {
		CaveTerrain terrain = new CaveTerrain();
		BlockPos start = new BlockPos(21, 69, 5);
		BlockPos goal = new BlockPos(27, 67, 5);
		List<Pathfinder.Step> path = Pathfinder.find(terrain, start, goal, 256);

		assertNotNull(path, "the cave edge must not end the trip");
		StringBuilder steps = new StringBuilder("caveEdgeFromTunnel path:");
		for (Pathfinder.Step step : path) {
			steps.append("\n  ").append(step.feet().toShortString());
			if (!step.dig().isEmpty()) {
				steps.append(" dig ").append(step.dig().stream().map(BlockPos::toShortString).toList());
			}
		}
		System.out.println(steps);
		assertEquals(start, path.get(0).feet());
		assertEquals(goal, path.get(path.size() - 1).feet());
		List<String> problems = unexecutable(terrain, path);
		assertTrue(problems.isEmpty(), "unexecutable transitions:\n" + String.join("\n", problems) + "\n" + steps);
	}

	@Test
	void noStepUpUnderALowCeiling() {
		// A one-block step at x=5 at the end of a 2-high tunnel (ceiling y=3 up to x=4,
		// y=4 from x=5 on): standing on the step fits, but the jump hits the ceiling at 4,3.
		FakeTerrain terrain = new FakeTerrain(0).block(5, 1, 0, -1.0);
		for (int x = -2; x <= 20; x++) {
			terrain.block(x, x <= 4 ? 3 : 4, 0, -1.0);
		}
		List<Pathfinder.Step> path = Pathfinder.find(terrain, START, new BlockPos(10, 1, 0), 256);

		// F-183: statt null ein Teilweg bis vor die niedrige Decke (ehrlich "stopped short").
		assertNotNull(path);
		assertTrue(path.stream().allMatch(step -> step.feet().getX() <= 4), "bleibt vor der Stufe");
	}

	@Test
	void stepUpUnderLeafDigsHeadroom() {
		// A one-block step at x=5 with a breakable leaf block right above the head at 4,3:
		// the jump from 4,1 needs that block gone, and there is no other way round.
		BlockPos leaf = new BlockPos(4, 3, 0);
		FakeTerrain terrain = new FakeTerrain(0).block(5, 1, 0, -1.0).block(4, 3, 0, 1.0);
		List<Pathfinder.Step> path = Pathfinder.find(terrain, START, new BlockPos(10, 1, 0), 256);

		assertNotNull(path, "a breakable block above the head must not block a step up");
		Pathfinder.Step stepUp = path.stream().filter(step -> step.feet().equals(new BlockPos(5, 2, 0)))
			.findFirst().orElseThrow();
		assertEquals(List.of(leaf), stepUp.dig(), "the step up digs its head room first");
		List<String> problems = unexecutable(terrain, path);
		assertTrue(problems.isEmpty(), "unexecutable transitions:\n" + String.join("\n", problems));
	}

	@Test
	void goalInsideBlock() {
		// A two-block tree trunk; the requested goal is the trunk's bottom block.
		BlockPos trunk = new BlockPos(10, 1, 0);
		FakeTerrain terrain = new FakeTerrain(3).block(10, 1, 0, 5.0).block(10, 2, 0, 5.0);
		List<Pathfinder.Step> path = Pathfinder.find(terrain, START, trunk, 256);

		assertNotNull(path);
		BlockPos end = path.get(path.size() - 1).feet();
		assertTrue(end.distManhattan(trunk) <= 1, "ends next to the trunk, was " + end);
		assertTrue(path.stream().noneMatch(step -> step.dig().contains(trunk)
			|| step.dig().contains(trunk.above())), "must not dig into the goal block");
	}

	/** F-008: eine 1-Block-Pfütze, die den ganzen Korridor sperrt, ist der einzige Weg. */
	@Test
	void shallowWaterIsCrossedInsteadOfNoPath() {
		FakeTerrain terrain = new FakeTerrain(1).wall(5, 3, -1.0);
		for (int z = -1; z <= 1; z++) {
			terrain.blocks.remove(new BlockPos(5, 1, z));
			terrain.blocks.remove(new BlockPos(5, 2, z));
			terrain.water(5, 1, z);
		}
		List<Pathfinder.Step> path = Pathfinder.find(terrain, START, new BlockPos(10, 1, 0), 256);

		assertNotNull(path, "a shallow puddle must be a way, not 'no path'");
		assertTrue(path.stream().anyMatch(step -> step.feet().getX() == 5 && step.feet().getY() == 1),
			"the path swims through the water instead of digging the wall");
		assertEquals(0, digSteps(path));
	}

	/** F-008: Kosten ×3 — ein kurzer trockener Umweg ist billiger als drei Wasserzellen. */
	@Test
	void dryDetourBeatsWater() {
		FakeTerrain terrain = new FakeTerrain(2);
		for (int x = 5; x <= 7; x++) {
			terrain.water(x, 1, 0);
		}
		List<Pathfinder.Step> path = Pathfinder.find(terrain, START, new BlockPos(10, 1, 0), 256);

		assertNotNull(path);
		assertTrue(path.stream().noneMatch(step -> terrain.swimmable(step.feet())),
			"three water cells cost 9 — the dry lane along z=2 must win");
	}

	/** F-008-Regel ohne Welt: Tiefe, Boden und Ausstieg entscheiden. */
	@Test
	void waterRuleNeedsShallowFloorAndExit() {
		assertTrue(Terrain.waterCrossable(true, true, false, true, true), "2 tief, Boden, Ausstieg");
		assertTrue(Terrain.waterCrossable(true, false, false, true, true), "1 tief, Kopf in Luft");
		assertFalse(Terrain.waterCrossable(true, true, true, true, true), "3 tief = verboten");
		assertFalse(Terrain.waterCrossable(true, false, false, false, true), "kein Boden = verboten");
		assertFalse(Terrain.waterCrossable(true, false, false, true, false), "kein Ausstieg = verboten");
		assertFalse(Terrain.waterCrossable(false, false, false, true, true), "keine Wasserzelle");
	}

	// ---- F-183: Baritone-artige Erweiterungen (Ziel-Toleranz, Graben, Bruecke) ----

	/** Sumpf-Fall: Ziel ist Luft ueber Wasser — der Planer endet am naechsten Ufer. */
	@Test
	void goalAboveWaterFindsNearbyShore() {
		FakeTerrain terrain = new FakeTerrain(4);
		for (int x = 8; x <= 12; x++) {
			for (int z = -4; z <= 4; z++) {
				terrain.water(x, 0, z); // Wasser statt Boden: Zelle ist Ueber-Wasser-Luft
			}
		}
		BlockPos goal = new BlockPos(10, 1, 0);
		List<Pathfinder.Step> path = Pathfinder.find(terrain, START, goal, 256);

		assertNotNull(path, "kein 'no path' fuer ein Ziel ueber Wasser");
		BlockPos end = path.get(path.size() - 1).feet();
		assertTrue(end.distManhattan(goal) <= 4, "endet am Ufer, war " + end);
	}

	/** Auch ein Ziel mitten im See liefert einen ehrlichen Teilweg statt null. */
	@Test
	void goalInWideWaterReturnsPartialPath() {
		FakeTerrain terrain = new FakeTerrain(4);
		for (int x = 4; x <= 40; x++) {
			for (int z = -4; z <= 4; z++) {
				terrain.water(x, 0, z);
			}
		}
		BlockPos goal = new BlockPos(25, 1, 0);
		List<Pathfinder.Step> path = Pathfinder.find(terrain, START, goal, 256);

		assertNotNull(path, "Teilweg bis ans Ufer statt 'no path'");
		BlockPos end = path.get(path.size() - 1).feet();
		assertTrue(end.distManhattan(goal) <= 4, "endet nah am Ziel (Schwimmzelle/Teilweg), war " + end);
	}

	/** Steinwelt: Luft nur wo eingetragen, alles andere ist grabbarer Stein. */
	private static final class DigTerrain implements Terrain {
		private final java.util.Set<BlockPos> air = new java.util.HashSet<>();

		DigTerrain air(int x1, int x2, int y1, int y2, int z) {
			for (int x = x1; x <= x2; x++) {
				for (int y = y1; y <= y2; y++) {
					air.add(new BlockPos(x, y, z));
				}
			}
			return this;
		}

		@Override
		public boolean passable(BlockPos p) {
			return air.contains(p);
		}

		@Override
		public boolean supported(BlockPos p) {
			return !air.contains(p);
		}

		@Override
		public double breakCost(BlockPos p) {
			return air.contains(p) ? 0.0 : 5.0;
		}
	}

	/** Zwei Raeume uebereinander: der Weg nach unten ist eine Treppe, nie ein Schacht. */
	@Test
	void digsDownIntoLowerRoom() {
		DigTerrain terrain = new DigTerrain().air(0, 3, 1, 2, 0).air(0, 3, -2, -1, 0);
		BlockPos goal = new BlockPos(2, -2, 0);
		List<Pathfinder.Step> path = Pathfinder.find(terrain, START, goal, 256);

		assertNotNull(path, "Abstieg per Treppe muss grabbar sein");
		assertEquals(goal, path.get(path.size() - 1).feet());
		assertTrue(digSteps(path) >= 1, "mindestens eine Decke aufgraben");
		assertTrue(path.stream().noneMatch(step -> {
			int i = path.indexOf(step);
			if (i == 0) return false;
			BlockPos prev = path.get(i - 1).feet();
			return prev.getX() == step.feet().getX() && prev.getZ() == step.feet().getZ() && step.feet().getY() < prev.getY();
		}), "kein senkrechter Abstieg (F-184)");
		assertTrue(unexecutable(terrain, path).isEmpty(), "Treppe ausfuehrbar: " + unexecutable(terrain, path));
	}

	/** Steinwelt unter der Oberflaeche: Ziel 4 Bloecke tiefer, direkter Schacht verboten. */
	@Test
	void neverDigsStraightDown() {
		DigTerrain terrain = new DigTerrain().air(0, 0, 1, 2, 0).air(3, 4, -3, -2, 0);
		BlockPos goal = new BlockPos(3, -3, 0);
		List<Pathfinder.Step> path = Pathfinder.find(terrain, START, goal, 256);

		assertNotNull(path, "Ziel muss per Treppe erreichbar sein");
		assertEquals(goal, path.get(path.size() - 1).feet());
		assertTrue(path.get(path.size() - 1).feet().getY() < START.getY(), "mindestens eine Ebene abgestiegen");
		for (int i = 1; i < path.size(); i++) {
			BlockPos prev = path.get(i - 1).feet();
			BlockPos cur = path.get(i).feet();
			assertFalse(prev.getX() == cur.getX() && prev.getZ() == cur.getZ(), "senkrechter Schritt bei " + prev + " -> " + cur);
		}
		assertTrue(unexecutable(terrain, path).isEmpty(), "Treppe ausfuehrbar: " + unexecutable(terrain, path));
	}

	/** F-184b: Ziel mitten im Fels — nicht in der eigenen Lufttasche stehenbleiben, sondern graben. */
	@Test
	void rockGoalDigsToToleranceInsteadOfStoppingInPocket() {
		DigTerrain terrain = new DigTerrain().air(0, 1, 1, 2, 0);
		BlockPos goal = new BlockPos(-5, 1, 0);
		List<Pathfinder.Step> path = Pathfinder.find(terrain, START, goal, 256);

		assertNotNull(path, "Ziel im Fels muss ergraben werden");
		BlockPos end = path.get(path.size() - 1).feet();
		assertTrue(end.getX() < 0, "darf nicht in der Start-Tasche stehenbleiben, war " + end);
		assertTrue(end.distManhattan(goal) <= 2, "kommt bis zur Ziel-Toleranz, war " + end);
		assertTrue(digSteps(path) >= 1, "muss Stein graben");
	}

	/** Zwei Etagen, dazwischen eine Wand: der Weg nach oben wird als Treppe gegraben. */
	@Test
	void digsStaircaseUp() {
		DigTerrain terrain = new DigTerrain().air(0, 2, 1, 2, 0).air(3, 6, 3, 4, 0);
		BlockPos goal = new BlockPos(5, 3, 0);
		List<Pathfinder.Step> path = Pathfinder.find(terrain, START, goal, 256);

		assertNotNull(path, "Treppe nach oben muss grabbar sein");
		assertEquals(goal, path.get(path.size() - 1).feet());
		assertTrue(digSteps(path) >= 1);
		assertTrue(path.stream().anyMatch(step -> step.feet().equals(new BlockPos(3, 2, 0))), "Absatz auf der Wand");
	}

	/** Luecke ohne Boden: mit Baubloecken im Inventar plant der A* eine Bruecke. */
	private static final class GapTerrain implements Terrain {
		@Override
		public boolean passable(BlockPos p) {
			return p.getY() >= 1;
		}

		@Override
		public boolean supported(BlockPos p) {
			return p.getY() == 0 && (p.getX() <= 1 || p.getX() >= 9) && Math.abs(p.getZ()) <= 2;
		}

		@Override
		public double breakCost(BlockPos p) {
			return -1.0;
		}

		@Override
		public boolean canPlace() {
			return true;
		}

		@Override
		public boolean replaceable(BlockPos p) {
			return p.getY() == 0 && p.getX() >= 2 && p.getX() <= 8 && Math.abs(p.getZ()) <= 2;
		}
	}

	@Test
	void bridgesOverGapWithBlocks() {
		GapTerrain terrain = new GapTerrain();
		BlockPos start = new BlockPos(1, 1, 0);
		BlockPos goal = new BlockPos(9, 1, 0);
		List<Pathfinder.Step> path = Pathfinder.find(terrain, start, goal, 256);

		assertNotNull(path, "Bruecke statt 'no path'");
		assertEquals(goal, path.get(path.size() - 1).feet());
		long placeSteps = path.stream().filter(Pathfinder.Step::needsPlace).count();
		assertEquals(7, placeSteps, "sieben Stuetzbloecke fuer x=2..8");
		assertTrue(path.stream().filter(Pathfinder.Step::needsPlace).allMatch(step -> step.place().equals(List.of(step.feet().below()))));
		assertEquals(0, digSteps(path));
	}

}
