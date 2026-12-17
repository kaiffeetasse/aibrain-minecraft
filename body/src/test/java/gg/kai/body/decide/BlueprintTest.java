package gg.kai.body.decide;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

/** B11.1: Materialliste und Reihenfolge aus dem Bauplan. */
class BlueprintTest {
    static Blueprint plan(String name, String wood) {
        return Blueprint.load(name).withWood(wood);
    }

    @Test
    @DisplayName("Holz im Plan wird die gewaehlte Holzart")
    void wood() {
        Blueprint hut = plan("huette", "spruce");
        assertEquals(7, hut.width());
        assertEquals(5, hut.height());
        assertEquals(7, hut.length());
        assertEquals("minecraft:spruce_log[axis=y]", hut.at(1, 1, 1));
        assertEquals("minecraft:air", hut.at(2, 1, 2));
        assertNull(hut.at(0, 0, 0)); // egal, bleibt wie es ist
    }

    @Test
    @DisplayName("Materialliste der Huette: Tuer zaehlt einmal, Wandfackel ist eine Fackel")
    void materials() {
        assertEquals(Map.of("spruce_planks", 81, "spruce_log", 12, "cobblestone", 25, "glass_pane", 2,
                "spruce_door", 1, "torch", 1), plan("huette", "spruce").materials());
    }

    @Test
    @DisplayName("Materialliste des Hauses")
    void houseMaterials() {
        Map<String, Integer> need = plan("haus", "oak").materials();
        assertEquals(1, need.get("oak_door"));
        assertEquals(3, need.get("torch"));
        assertEquals(26, need.get("glass_pane"));
        assertEquals(List.of("cobblestone", "glass_pane", "oak_door", "oak_log", "oak_planks", "oak_stairs", "torch"),
                need.keySet().stream().sorted().toList());
    }

    @Test
    @DisplayName("Reihenfolge: erst der Rohbau von unten nach oben, dann Tueren und Fackeln")
    void order() {
        List<Blueprint.Step> steps = plan("haus", "oak").order();
        int firstLate = 0;
        while (!steps.get(firstLate).late()) firstLate++;
        for (int i = 0; i < steps.size(); i++) {
            Blueprint.Step step = steps.get(i);
            boolean attached = step.block().contains("door") || step.block().contains("torch");
            assertEquals(attached, step.late(), step.toString());
            assertEquals(attached, i >= firstLate, step.toString());
            if (i > 0 && steps.get(i - 1).late() == step.late()) assertTrue(steps.get(i - 1).y() <= step.y());
        }
        assertEquals(5, steps.size() - firstLate); // zwei Tuerhaelften, drei Fackeln
        assertTrue(steps.stream().noneMatch(step -> step.block().equals("minecraft:air")));
    }

    @Test
    @DisplayName("Holzart: was er dabeihat, sonst was in der Naehe waechst, sonst Eiche")
    void chooseWood() {
        assertEquals("spruce", Wood.choose(Map.of("spruce_log", 20, "oak_planks", 4), Map.of("birch_log", 90)));
        assertEquals("birch", Wood.choose(Map.of("cobblestone", 64), Map.of("birch_log", 30, "oak_log", 5)));
        assertEquals("dark_oak", Wood.choose(Map.of(), Map.of("dark_oak_log", 12, "crimson_stem", 40)));
        assertEquals("oak", Wood.choose(Map.of(), Map.of()));
        assertEquals("cherry", Wood.choose(Map.of("cherry_planks", 64, "oak_log", 2), Map.of()));
    }
}
