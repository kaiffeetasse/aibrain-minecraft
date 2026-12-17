package gg.kai.body.decide;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.List;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

/** B11.3: Hausprüfung. Boden, Wände, Dach, Tür, Licht, nichts schwebt. */
class HouseCheckTest {
    private static final String AIR = "minecraft:air";

    private static List<String> check(Blueprint plan) {
        return HouseCheck.problems(plan);
    }

    private static void assertProblem(String word, List<String> problems) {
        assertTrue(problems.stream().anyMatch(problem -> problem.contains(word)), word + " fehlt in " + problems);
    }

    @Test
    @DisplayName("Huette und Haus bestehen")
    void plansPass() {
        assertEquals(List.of(), check(BlueprintTest.plan("huette", "oak")));
        assertEquals(List.of(), check(BlueprintTest.plan("haus", "spruce")));
    }

    @Test
    @DisplayName("Loch im Boden")
    void floor() {
        assertProblem("Boden", check(BlueprintTest.plan("huette", "oak").with(3, 0, 3, AIR)));
    }

    @Test
    @DisplayName("Loch in der Wand")
    void wall() {
        assertProblem("Wand", check(BlueprintTest.plan("haus", "oak").with(1, 2, 2, AIR)));
    }

    @Test
    @DisplayName("Loch im Dach")
    void roof() {
        assertProblem("Dach", check(BlueprintTest.plan("huette", "oak").with(3, 4, 3, AIR)));
    }

    @Test
    @DisplayName("ohne Tuer kommt keiner rein")
    void door() {
        Blueprint plan = BlueprintTest.plan("huette", "oak").with(3, 1, 5, "minecraft:oak_planks")
                .with(3, 2, 5, "minecraft:oak_planks");
        assertProblem("Tür", check(plan));
    }

    @Test
    @DisplayName("ohne Fackel ist es innen dunkel")
    void light() {
        assertProblem("dunkel", check(BlueprintTest.plan("huette", "oak").with(3, 2, 2, AIR)));
    }

    @Test
    @DisplayName("ein Block ohne Halt schwebt")
    void floating() {
        assertProblem("schwebt", check(BlueprintTest.plan("haus", "oak").with(10, 2, 12, "minecraft:oak_planks")));
    }
}
