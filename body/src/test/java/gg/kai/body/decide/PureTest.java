package gg.kai.body.decide;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import org.junit.jupiter.api.Test;

/** Entscheidungen bleiben ohne Minecraft testbar: in diesem Paket ist nichts davon erlaubt. */
class PureTest {
    @Test
    void decisionsDoNotTouchTheGame() throws IOException {
        try (var files = Files.walk(Path.of("src/main/java/gg/kai/body/decide"))) {
            List<Path> sources = files.filter(f -> f.toString().endsWith(".java")).toList();
            assertFalse(sources.isEmpty());
            for (Path source : sources) {
                List<String> forbidden = Files.readAllLines(source).stream()
                        .filter(line -> line.matches(".*\\b(net\\.minecraft|baritone|adris)\\..*")).toList();
                assertEquals(List.of(), forbidden, source.toString());
            }
        }
    }
}
