package gg.kai.body.decide;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.List;
import java.util.Map;
import com.fasterxml.jackson.databind.ObjectMapper;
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
        Blueprint hut = plan("hut", "spruce");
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
                "spruce_door", 1, "torch", 1), plan("hut", "spruce").materials());
    }

    @Test
    @DisplayName("Materialliste des Hauses")
    void houseMaterials() {
        Map<String, Integer> need = plan("house", "oak").materials();
        assertEquals(1, need.get("oak_door"));
        assertEquals(3, need.get("torch"));
        assertEquals(26, need.get("glass_pane"));
        assertEquals(List.of("cobblestone", "glass_pane", "oak_door", "oak_log", "oak_planks", "oak_stairs", "torch"),
                need.keySet().stream().sorted().toList());
    }

    @Test
    @DisplayName("Reihenfolge: erst der Rohbau von unten nach oben, dann Tueren und Fackeln")
    void order() {
        List<Blueprint.Step> steps = plan("house", "oak").order();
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
    @DisplayName("Importierter Plan mit Palette: -1 bleibt, -2 ist Luft, Index zeigt auf Blockzustand")
    void palettePlan() throws Exception {
        Blueprint imported = Blueprint.parse(new ObjectMapper().readTree("""
                {"title":"Imported","palette":["oak_planks","oak_stairs[facing=east,half=bottom]"],
                 "cells":[[[-1,0],[-2,1]]]}"""));
        assertEquals("Imported", imported.title());
        assertEquals(2, imported.width());
        assertEquals(2, imported.length());
        assertNull(imported.at(0, 0, 0));
        assertEquals("minecraft:oak_planks", imported.at(1, 0, 0));
        assertEquals(Blueprint.AIR, imported.at(0, 0, 1));
        assertEquals("minecraft:oak_stairs[facing=east,half=bottom]", imported.at(1, 0, 1));
        assertEquals(Map.of("oak_planks", 1, "oak_stairs", 1), imported.materials());
    }

    @Test
    @DisplayName("Farm-Bloecke: Eimer, Erde plus Hacke, Saatgut und Redstone als Material")
    void farmMaterials() throws Exception {
        Blueprint farm = Blueprint.parse(new ObjectMapper().readTree("""
                {"title":"Farm","palette":["farmland","water","wheat","redstone_wire","stone"],
                 "cells":[[[0,1,2,3,4]]]}"""));
        assertEquals(Map.of("dirt", 1, "wooden_hoe", 1, "water_bucket", 1, "wheat_seeds", 1,
                "redstone", 1, "stone", 1), farm.materials());
        assertTrue(Blueprint.attached("minecraft:farmland"));
        assertTrue(Blueprint.attached("minecraft:water"));
        assertTrue(Blueprint.attached("minecraft:wheat[age=7]"));
        assertTrue(Blueprint.attached("minecraft:redstone_wire[power=15]"));
    }

    @Test
    @DisplayName("Importierter Farm-Plan: Umrandung/Farmland vor Wasser auf gleicher Hoehe")
    void importedFarmOrder() {
        Blueprint farm = Blueprint.load("imported_farm");
        List<Blueprint.Step> steps = farm.order();
        int farmland = -1, water = 1000;
        for (int i = 0; i < steps.size(); i++) {
            Blueprint.Step step = steps.get(i);
            if (step.block().startsWith("minecraft:farmland")) farmland = Math.max(farmland, i);
            if (step.block().startsWith("minecraft:water")) water = Math.min(water, i);
        }
        assertTrue(farmland >= 0 && farmland < water, farmland + " < " + water);
        assertTrue(farm.materials().containsKey("wooden_hoe"));
        assertTrue(farm.materials().containsKey("water_bucket"));
    }

    @Test
    @DisplayName("Details: Wandschild braucht ein stehendes Schild, Bett und Schiene sind spaete Hand-Bloecke")
    void moreItems() {
        assertEquals("oak_sign", Blueprint.item("minecraft:oak_wall_sign[facing=north]"));
        assertEquals("red_bed", Blueprint.item("minecraft:red_bed[facing=north,part=foot]"));
        assertEquals("rail", Blueprint.item("minecraft:rail[shape=north_south]"));
        assertTrue(Blueprint.attached("minecraft:red_bed[part=foot]"));
        assertTrue(Blueprint.attached("minecraft:oak_wall_sign[facing=north]"));
        assertTrue(Blueprint.attached("minecraft:oak_button[face=wall,facing=north]"));
        assertTrue(Blueprint.attached("minecraft:rail[shape=north_south]"));
    }

    @Test
    @DisplayName("Katalog kennt feste, erzeugte und kuratierte Web-Plaene mit Metadaten")
    void catalogHasBuiltins() {
        List<String> names = Blueprint.catalog().stream().map(Blueprint.Named::name).toList();
        assertTrue(names.containsAll(List.of("hut", "house", "for_1", "for_2", "for_6",
                "web_tiny_starter_home", "web_medieval_house", "web_sugar_cane_farm")));
        Blueprint web = Blueprint.load("web_tiny_starter_home");
        assertTrue(web.meta().path("curated").asBoolean());
        assertEquals("house", web.meta().path("kind").asText());
    }

    @Test
    @DisplayName("Die index.json neben den heruntergeladenen Plaenen ist kein Plan und kippt den Katalog nicht")
    void indexIsNoPlan() throws Exception {
        var index = new ObjectMapper().readTree("{\"plans\": {\"abfielder_1\": {\"title\": \"Door\"}}}");
        assertThrows(IllegalArgumentException.class, () -> Blueprint.parse(index));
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
