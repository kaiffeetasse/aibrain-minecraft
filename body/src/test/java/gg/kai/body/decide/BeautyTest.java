package gg.kai.body.decide;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.List;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

/** B11.5: Das Haus erfuellt die messbaren Bauregeln aus docs/GAME_KNOWLEDGE.md. */
class BeautyTest {
    private static void assertProblem(String word, List<String> problems) {
        assertTrue(problems.stream().anyMatch(problem -> problem.contains(word)), word + " fehlt in " + problems);
    }

    @Test
    @DisplayName("the timber-framed house meets all rules with every wood type")
    void housePasses() {
        for (String wood : Wood.KINDS) assertEquals(List.of(), Beauty.problems(BlueprintTest.plan("house", wood)), wood);
    }

    @Test
    @DisplayName("die Huette ist nur zum Ausprobieren: zu wenig Fenster, kein Tiefenspiel")
    void hutIsPlain() {
        List<String> problems = Beauty.problems(BlueprintTest.plan("hut", "oak"));
        assertProblem("Fenster", problems);
        assertProblem("Tiefe", problems);
    }

    @Test
    @DisplayName("Erde, Gras und Sand gehoeren nicht in die Wand")
    void noDirt() {
        assertProblem("Erde", Beauty.problems(BlueprintTest.plan("house", "oak").with(1, 2, 2, "minecraft:dirt")));
    }

    @Test
    @DisplayName("eine lange glatte Wand faellt auf")
    void smoothWall() {
        Blueprint plan = BlueprintTest.plan("house", "oak");
        for (int z = 1; z <= 11; z++) plan = plan.with(1, 2, z, "minecraft:oak_planks");
        assertProblem("glatt", Beauty.problems(plan));
    }

    @Test
    @DisplayName("zu viele Baustoffe aussen sehen unruhig aus")
    void tooManyMaterials() {
        Blueprint plan = BlueprintTest.plan("house", "oak").with(1, 2, 2, "minecraft:bricks")
                .with(1, 2, 3, "minecraft:mossy_cobblestone");
        assertProblem("Baustoffe", Beauty.problems(plan));
    }

    @Test
    @DisplayName("Dach ohne Ueberstand")
    void overhang() {
        Blueprint plan = BlueprintTest.plan("hut", "oak");
        for (int i = 0; i < 7; i++) {
            plan = plan.with(i, 4, 0, null).with(i, 4, 6, null).with(0, 4, i, null).with(6, 4, i, null);
        }
        assertProblem("Überstand", Beauty.problems(plan));
    }
}
