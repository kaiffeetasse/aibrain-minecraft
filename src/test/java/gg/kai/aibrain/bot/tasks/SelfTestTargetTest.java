package gg.kai.aibrain.bot.tasks;

import net.minecraft.core.BlockPos;
import org.junit.jupiter.api.Test;

import java.util.Set;
import java.util.function.Predicate;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;

class SelfTestTargetTest {
	private static final BlockPos ORIGIN = new BlockPos(0, 74, 0);

	/** Everything at y >= 74 is air, everything below is solid, except the given holes. */
	private static Predicate<BlockPos> terrain(Set<BlockPos> holes) {
		return p -> p.getY() >= 74 || holes.contains(p);
	}

	@Test
	void flatGroundUsesPlusX() {
		assertEquals(new BlockPos(2, 74, 0), SelfTestTask.chooseTarget(ORIGIN, terrain(Set.of())));
	}

	@Test
	void slopeSkipsSpotWithoutSupport() {
		// Real failure on the docker world: +2 had ground, the old fallback jumped to
		// -2 whose support (-2 73 0) was air -> placeBlock clicked into air -> timeout.
		Set<BlockPos> holes = Set.of(new BlockPos(2, 73, 0), new BlockPos(-2, 73, 0));
		assertEquals(new BlockPos(0, 74, 2), SelfTestTask.chooseTarget(ORIGIN, terrain(holes)));
	}

	@Test
	void noSupportAnywhereReturnsNull() {
		assertNull(SelfTestTask.chooseTarget(ORIGIN, p -> true));
	}
}
