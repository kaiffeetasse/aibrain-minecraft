package gg.kai.body.decide;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.List;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

/** E9.1: vor dem Endkampf pruefen, ob alles fuer die Kristalle dabei ist. */
class KitTest {
    @Test
    @DisplayName("vollstaendig: Bogen, 64 Pfeile, Essen, Bloecke, Wassereimer")
    void complete() {
        assertTrue(Kit.missing(1, 64, 16, 64, 1).isEmpty());
    }

    @Test
    @DisplayName("meldet genau die fehlenden Sachen in fester Reihenfolge")
    void missing() {
        assertEquals(List.of("bogen", "pfeile", "essen", "bloecke", "wassereimer"),
                Kit.missing(0, 63, 15, 63, 0));
    }

    @Test
    @DisplayName("jedes einzelne Teil kann fehlen")
    void eachPart() {
        assertEquals(List.of("bogen"), Kit.missing(0, 64, 16, 64, 1));
        assertEquals(List.of("pfeile"), Kit.missing(1, 63, 16, 64, 1));
        assertEquals(List.of("essen"), Kit.missing(1, 64, 15, 64, 1));
        assertEquals(List.of("bloecke"), Kit.missing(1, 64, 16, 63, 1));
        assertEquals(List.of("wassereimer"), Kit.missing(1, 64, 16, 64, 0));
    }
}
