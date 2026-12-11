package gg.kai.connector;

import net.minecraft.client.player.LocalPlayer;
import net.minecraft.core.BlockPos;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.state.BlockState;

/**
 * What the pathfinder needs to know about a block position.
 *
 * <p>Kept free of {@link Level} so the planner can be unit-tested with a fake world.</p>
 */
interface Terrain {
	/** Break cost of a block the planner may dig through. */
	double DIG_COST = 5.0;

	/**
	 * Zellen, die der Bot selbst per /place gesetzt hat. Der Planer darf sie nicht
	 * wegschaufeln: sonst tunnelt er sich durch die eigene Hauswand, sobald das Ziel
	 * draussen liegt (F-013/F-023/F-035 — belegt 11.12. 16:50 und 17:24).
	 */
	java.util.Set<Long> OWN_BLOCKS = java.util.concurrent.ConcurrentHashMap.newKeySet();

	/** Einmal geladen, danach false — die Datei waechst nur, wird nie neu gelesen. */
	java.util.concurrent.atomic.AtomicBoolean OWN_LOADED = new java.util.concurrent.atomic.AtomicBoolean(false);

	/** A confirmed placement is off-limits for pathfinding digs. */
	static void protect(BlockPos p) {
		if (p == null) return;
		OWN_BLOCKS.add(p.asLong());
		// F-041: auch auf Platte, damit ein Neustart die eigenen Flicken nicht wieder
		// grab-bar macht (Diorite faellt aus built() heraus).
		OwnBlockStore.append(OwnBlockStore.configuredPath(), p.asLong());
	}

	static boolean isProtected(BlockPos p) {
		ensureOwnBlocksLoaded();
		return OWN_BLOCKS.contains(p.asLong());
	}

	/** Holt die persistierten Zellen einmal pro Prozess nach (Join oder erste Abfrage). */
	static void ensureOwnBlocksLoaded() {
		if (OWN_LOADED.compareAndSet(false, true)) {
			OWN_BLOCKS.addAll(OwnBlockStore.load(OwnBlockStore.configuredPath()));
		}
	}

	static void clearProtected() {
		OWN_BLOCKS.clear();
	}

	/** The player's body fits through this position (no collision shape). */
	boolean passable(BlockPos p);

	/** A player standing on top of this position does not fall. */
	boolean supported(BlockPos p);

	/**
	 * Cost of breaking the block at {@code p}; negative means it must not be broken.
	 * Only consulted for positions that are not {@link #passable passable}.
	 */
	double breakCost(BlockPos p);

	/** Terrain backed by the client's chunk data; {@code player} may be null (then nothing is breakable). */
	static Terrain of(Level level, LocalPlayer player) {
		return new LevelTerrain(level, player);
	}

	final class LevelTerrain implements Terrain {
		private final Level level;
		private final LocalPlayer player;

		LevelTerrain(Level level, LocalPlayer player) {
			this.level = level;
			this.player = player;
		}

		@Override
		public boolean passable(BlockPos p) {
			BlockState state = level.getBlockState(p);
			// Wasser und Lava sind keine Wege: der Bot ist im Dschungel ertrunken,
			// weil der Planer sie als frei ansah. Lieber Umweg als Tod.
			if (!state.getFluidState().isEmpty()) return false;
			// Türen sind begehbar, wenn der Walker sie vorher öffnet (F-021).
			// Ohne das war das eigene Haus nach dem Wand-Schutz (siehe built())
			// von außen unerreichbar — "no path" in den Flur.
			if (state.is(net.minecraft.tags.BlockTags.DOORS)) return true;
			return state.getCollisionShape(level, p).isEmpty();
		}

		@Override
		public boolean supported(BlockPos p) {
			BlockState state = level.getBlockState(p);
			// Wasser trägt nicht. Vorher galt eine Wasserzelle als Boden, der Planer
			// schickte den Bot mitten in die Pfütze und er kam nicht mehr heraus
			// (01:08, 01:50 und 01:56 je einmal). Nur feste Blöcke tragen.
			return !state.getCollisionShape(level, p).isEmpty();
		}

		@Override
		public double breakCost(BlockPos p) {
			if (passable(p)) {
				return 0.0;
			}
			BlockState state = level.getBlockState(p);
			if (player == null
				|| isProtected(p)
				|| built(state)
				|| state.getDestroySpeed(level, p) < 0
				|| !state.getFluidState().isEmpty()
				|| hazard(state.getBlock())
				|| !level.getBlockState(p.above()).getFluidState().isEmpty()
				|| state.getDestroyProgress(player, level, p) <= 0) {
				return -1.0;
			}
			return DIG_COST;
		}

		private static boolean hazard(Block block) {
			return block == Blocks.FIRE || block == Blocks.SOUL_FIRE || block == Blocks.LAVA
				|| block == Blocks.MAGMA_BLOCK;
		}

		/**
		 * Gebaute Blöcke sind kein Tunnel-Material: wer durch Bretter, Türen oder Glas
		 * gräbt, reißt das eigene Haus ein (F-013/F-023/F-035). Steine/Erde/Blätter
		 * bleiben grabbar, damit Tunnel und Urwaldwege weiter funktionieren.
		 */
		private static boolean built(BlockState state) {
			Block block = state.getBlock();
			return state.is(net.minecraft.tags.BlockTags.PLANKS)
				|| state.is(net.minecraft.tags.BlockTags.DOORS)
				|| state.is(net.minecraft.tags.BlockTags.TRAPDOORS)
				|| state.is(net.minecraft.tags.BlockTags.WOOL)
				|| block == Blocks.COBBLESTONE
				|| block == Blocks.MOSSY_COBBLESTONE
				|| block == Blocks.STONE_BRICKS
				|| block == Blocks.BRICKS
				|| block == Blocks.GLASS
				|| block == Blocks.GLASS_PANE
				|| block == Blocks.CRAFTING_TABLE
				|| block == Blocks.CHEST
				|| block == Blocks.FURNACE
				|| block == Blocks.TORCH
				|| block == Blocks.WALL_TORCH;
		}
	}
}
