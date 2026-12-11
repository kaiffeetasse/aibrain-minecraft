package gg.kai.connector;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Set;

/**
 * Persistente Liste der Zellen, die der Bot selbst gesetzt hat (F-041).
 *
 * <p>{@link Terrain#OWN_BLOCKS} lebte nur im Prozess: nach jedem Dienst-Neustart waren
 * die eigenen Flicken (z. B. Diorite in der Hauswand) wieder grab-bar, und der
 * A*-Dig-Pfad hat sich erneut durch die Wand getunnelt (F-023/F-035). Die Datei
 * wird beim Join geladen und bei jeder bestaetigten Platzierung fortgeschrieben —
 * bewusst als Klartext (eine lange Blockposition je Zeile), damit man sie lesen kann.
 *
 * <p>Alle Datei-Fehler sind best effort: ohne Datei plant der Pfad wie vorher, der
 * Lauf darf daran nie scheitern.
 */
final class OwnBlockStore {
	private OwnBlockStore() {
	}

	/** Liest gespeicherte Zellen; fehlende/kaputte Datei = leere Menge. */
	static Set<Long> load(Path file) {
		Set<Long> out = new LinkedHashSet<>();
		if (file == null) return out;
		try {
			if (!Files.exists(file)) return out;
			List<String> lines = Files.readAllLines(file, StandardCharsets.UTF_8);
			for (String line : lines) {
				String trimmed = line.trim();
				if (trimmed.isEmpty()) continue;
				try {
					out.add(Long.parseLong(trimmed));
				} catch (NumberFormatException ignored) {
					// eine kaputte Zeile darf die uebrigen nicht verwerfen
				}
			}
		} catch (IOException ignored) {
			// best effort
		}
		return out;
	}

	/** Haengt eine Zelle an; Fehler werden geschluckt. */
	static void append(Path file, long packed) {
		if (file == null) return;
		try {
			Path parent = file.getParent();
			if (parent != null) Files.createDirectories(parent);
			Files.writeString(file, Long.toString(packed) + System.lineSeparator(), StandardCharsets.UTF_8,
					StandardOpenOption.CREATE, StandardOpenOption.APPEND);
		} catch (IOException ignored) {
			// best effort
		}
	}

	/** Datei aus der JVM-Property {@code aibrain.ownBlocks}; null = nicht konfiguriert. */
	static Path configuredPath() {
		String value = System.getProperty("aibrain.ownBlocks");
		if (value == null || value.isBlank()) return null;
		return Path.of(value);
	}
}
