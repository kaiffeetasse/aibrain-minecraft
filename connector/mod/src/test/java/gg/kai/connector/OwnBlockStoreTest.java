package gg.kai.connector;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Set;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

/** F-041: eigene Platzierungen muessen einen Prozess-Neustart ueberleben. */
class OwnBlockStoreTest {
	@Test
	void roundTrip(@TempDir Path dir) {
		Path file = dir.resolve("own-blocks.txt");
		OwnBlockStore.append(file, 123456789L);
		OwnBlockStore.append(file, -987654321L);
		Set<Long> loaded = OwnBlockStore.load(file);
		assertEquals(2, loaded.size());
		assertTrue(loaded.contains(123456789L));
		assertTrue(loaded.contains(-987654321L));
	}

	@Test
	void missingFileIsEmpty(@TempDir Path dir) {
		assertTrue(OwnBlockStore.load(dir.resolve("nichts.txt")).isEmpty());
		assertTrue(OwnBlockStore.load(null).isEmpty());
	}

	@Test
	void brokenLinesDoNotDropGoodOnes(@TempDir Path dir) throws Exception {
		Path file = dir.resolve("own-blocks.txt");
		Files.writeString(file, "42\nkeine zahl\n\n7\n", StandardCharsets.UTF_8);
		Set<Long> loaded = OwnBlockStore.load(file);
		assertEquals(2, loaded.size());
		assertTrue(loaded.contains(42L));
		assertTrue(loaded.contains(7L));
	}

	@Test
	void appendCreatesParentDirectories(@TempDir Path dir) {
		Path file = dir.resolve("state").resolve("own-blocks.txt");
		OwnBlockStore.append(file, 5L);
		assertTrue(Files.exists(file));
		assertTrue(OwnBlockStore.load(file).contains(5L));
	}

	@Test
	void unconfiguredPropertyMeansNoFile() {
		String previous = System.getProperty("aibrain.ownBlocks");
		try {
			System.clearProperty("aibrain.ownBlocks");
			assertEquals(null, OwnBlockStore.configuredPath());
			System.setProperty("aibrain.ownBlocks", "/tmp/x.txt");
			assertEquals(Path.of("/tmp/x.txt"), OwnBlockStore.configuredPath());
		} finally {
			if (previous == null) System.clearProperty("aibrain.ownBlocks");
			else System.setProperty("aibrain.ownBlocks", previous);
		}
	}
}
