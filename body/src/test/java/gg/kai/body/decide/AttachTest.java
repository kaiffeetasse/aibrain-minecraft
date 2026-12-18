package gg.kai.body.decide;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;

import java.util.Set;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

/** B11.2: Was Baritone nicht schafft, setzt der Koerper selbst. Wohin stellen, wohin klicken, wohin schauen? */
class AttachTest {
    private static final Set<String> ALL = Set.of("down", "up", "north", "south", "west", "east");

    @Test
    @DisplayName("Tuer nach Norden: von Sueden aus auf den Boden darunter klicken und nach Norden schauen")
    void door() {
        Attach door = Attach.of("minecraft:oak_door[facing=north,half=lower,hinge=left,open=false]");
        assertEquals(new Attach(0, -1, 0, "up", "north", 0, 1, false), door);
        assertEquals(new Attach(0, -1, 0, "up", "west", 1, 0, false), Attach.of("minecraft:spruce_door[facing=west,half=lower]"));
    }

    @Test
    @DisplayName("Wandfackel nach Sueden haengt an der Wand im Norden, er steht davor")
    void wallTorch() {
        Attach torch = Attach.of("minecraft:wall_torch[facing=south]");
        assertEquals(new Attach(0, 0, -1, "south", null, 0, 1, false), torch);
        assertEquals(new Attach(1, 0, 0, "west", null, -1, 0, false), Attach.of("minecraft:wall_torch[facing=west]"));
    }

    @Test
    @DisplayName("Fackel auf dem Boden; gewoehnliche Bloecke entscheidet erst der Halt ringsum")
    void standing() {
        assertEquals(new Attach(0, -1, 0, "up", null, 0, 1, false), Attach.of("minecraft:torch"));
        assertNull(Attach.of("minecraft:oak_planks"));
    }

    @Test
    @DisplayName("Senkrechter Stamm: nur auf den Block darunter oder von unten an den darueber")
    void log() {
        assertEquals(new Attach(0, -1, 0, "up", null, 0, 0, false), Attach.place("minecraft:oak_log[axis=y]", ALL));
        assertEquals(new Attach(0, 1, 0, "down", null, 0, 0, false),
                Attach.place("minecraft:oak_log[axis=y]", Set.of("up", "west")));
        assertNull(Attach.place("minecraft:oak_log[axis=y]", Set.of("west", "east")));
        assertEquals(new Attach(-1, 0, 0, "east", null, 0, 0, false),
                Attach.place("minecraft:spruce_log[axis=x]", Set.of("down", "west")));
    }

    @Test
    @DisplayName("Bretter, Glas, Stein: am liebsten auf den Block darunter, sonst an die Seite")
    void plain() {
        assertEquals(new Attach(0, -1, 0, "up", null, 0, 0, false), Attach.place("minecraft:oak_planks", ALL));
        assertEquals(new Attach(0, 0, 1, "north", null, 0, 0, false), Attach.place("minecraft:glass_pane", Set.of("south")));
        assertNull(Attach.place("minecraft:cobblestone", Set.of()));
    }

    @Test
    @DisplayName("Farm: Erde, Wasser, Saatgut und Redstone werden auf den Block darunter gesetzt")
    void farmBlocks() {
        assertEquals(new Attach(0, -1, 0, "up", null, 0, 0, false), Attach.of("minecraft:farmland"));
        assertEquals(new Attach(0, -1, 0, "up", null, 0, 0, false), Attach.of("minecraft:water"));
        assertEquals(new Attach(0, -1, 0, "up", null, 0, 0, false), Attach.of("minecraft:wheat[age=7]"));
        assertEquals(new Attach(0, -1, 0, "up", null, 0, 0, false), Attach.of("minecraft:redstone_wire[power=0]"));
        assertEquals(new Attach(0, -1, 0, "up", "north", 0, 0, false),
                Attach.of("minecraft:repeater[facing=north,delay=1]"));
    }

    @Test
    @DisplayName("Bett, Schild, Falltuer, Knopf, Hebel, Schiene und haengende Laterne")
    void moreBlocks() {
        assertEquals(new Attach(0, -1, 0, "up", "north", 0, 0, false),
                Attach.of("minecraft:red_bed[facing=north,part=foot]"));
        assertEquals(new Attach(0, -1, 0, "up", null, 0, 0, false),
                Attach.of("minecraft:oak_sign[rotation=0]"));
        assertEquals(new Attach(0, 0, -1, "south", null, 0, 1, false),
                Attach.of("minecraft:oak_wall_sign[facing=south]"));
        assertEquals(new Attach(0, 1, 0, "down", null, 0, 1, false),
                Attach.of("minecraft:lantern[hanging=true]"));
        assertEquals(new Attach(0, -1, 0, "up", "east", 0, 0, false),
                Attach.of("minecraft:spruce_fence_gate[facing=east]"));
        assertEquals(new Attach(0, -1, 0, "up", null, 0, 0, false),
                Attach.of("minecraft:rail[shape=north_south]"));
        assertEquals(new Attach(0, 0, 1, "north", null, 0, -1, false),
                Attach.of("minecraft:oak_button[face=wall,facing=north]"));
        assertEquals(new Attach(0, -1, 0, "up", "east", 0, 0, false),
                Attach.of("minecraft:lever[face=floor,facing=east]"));
    }

    @Test
    @DisplayName("Treppe: Blickrichtung ist die Richtung, obere Haelfte von unten oder oben an der Seite klicken")
    void stairs() {
        assertEquals(new Attach(0, -1, 0, "up", "north", 0, 0, false),
                Attach.place("minecraft:spruce_stairs[facing=north,half=bottom,shape=straight]", ALL));
        assertEquals(new Attach(0, 1, 0, "down", "east", 0, 0, false),
                Attach.place("minecraft:spruce_stairs[facing=east,half=top]", ALL));
        assertEquals(new Attach(0, 0, -1, "south", "east", 0, 0, true),
                Attach.place("minecraft:spruce_stairs[facing=east,half=top]", Set.of("north", "down")));
    }
}
