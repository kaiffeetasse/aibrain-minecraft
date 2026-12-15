package gg.kai.aibrain.bot.tasks;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;

import java.util.HashSet;
import java.util.List;
import java.util.Set;
import java.util.function.Predicate;
import net.minecraft.core.BlockPos;
import org.junit.jupiter.api.Test;

/** F-184: legGoal-Standzelle kommt aus der Säule selbst, nicht aus Offsets um die Biom-Y. */
class LegGoalColumnTest {

	private static Predicate<BlockPos> in(Set<BlockPos> cells) {
		return cells::contains;
	}

	/** Welt: Boden bei y40, Blätterdach (kein Boden) bei y55..58, Ziel-Y war 90 (altes ±24-Fenster griff nicht). */
	@Test
	void findsGroundFarBelowBiomeYAndSkipsCanopy() {
		Set<BlockPos> solid = new HashSet<>();
		for (int y = 0; y <= 40; y++) {
			solid.add(new BlockPos(5, y, 7));
		}
		for (int y = 55; y <= 58; y++) {
			solid.add(new BlockPos(5, y, 7)); // Blätter: solid, aber kein Ground-Prädikat
		}
		Predicate<BlockPos> passable = pos -> !solid.contains(pos);
		Predicate<BlockPos> ground = pos -> pos.getY() <= 40 && solid.contains(pos);
		Predicate<BlockPos> blocked = pos -> false;
		assertEquals(new BlockPos(5, 41, 7),
				GatherWoodTask.standInColumn(5, 7, 90 - 64, 90 + 32, passable, ground, blocked));
	}

	@Test
	void waterCellsAreNotStandCells() {
		Set<BlockPos> solid = new HashSet<>(Set.of(new BlockPos(1, 10, 2)));
		Predicate<BlockPos> passable = pos -> !solid.contains(pos);
		Predicate<BlockPos> ground = pos -> solid.contains(pos);
		Predicate<BlockPos> blocked = pos -> pos.equals(new BlockPos(1, 11, 2));
		assertNull(GatherWoodTask.standInColumn(1, 2, 0, 20, passable, ground, blocked));
	}

	@Test
	void centreColumnFirstAndNearestOrder() {
		List<BlockPos> columns = GatherWoodTask.legColumns(10, 20, 1);
		assertEquals(9, columns.size());
		assertEquals(new BlockPos(10, 0, 20), columns.get(0));
		assertEquals(new BlockPos(9, 0, 20), columns.get(1));
	}
}
