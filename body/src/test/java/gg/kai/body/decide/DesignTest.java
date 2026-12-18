package gg.kai.body.decide;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.List;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

/** B12.1: Aus "Haus fuer N Personen" wird ein gueltiger Bauplan. */
class DesignTest {
    private static int rooms(Blueprint plan) {
        Space space = new Space(plan);
        int rooms = 0;
        for (int z = 0; z < plan.length(); z++) {
            for (int x = 0; x < plan.width(); x++) if (space.inside(x, 1, z)) rooms++;
        }
        return rooms;
    }

    @Test
    @DisplayName("fuer 1 bis 6 Personen ein Haus: Boden, Waende, Dach, Tuer, Licht, nichts schwebt")
    void validHouse() {
        for (int persons = 1; persons <= Design.MOST; persons++) {
            for (String wood : Wood.KINDS) {
                Blueprint plan = Design.house(persons).withWood(wood);
                assertEquals(List.of(), HouseCheck.problems(plan), persons + " Personen, " + wood);
            }
        }
    }

    @Test
    @DisplayName("jede Person bekommt mindestens 4 Felder Boden, und mehr Personen heisst nie weniger Platz")
    void growsWithPersons() {
        int before = 0;
        for (int persons = 1; persons <= Design.MOST; persons++) {
            int rooms = rooms(Design.house(persons));
            assertTrue(rooms >= 4 * persons, persons + " Personen, " + rooms + " Felder");
            assertTrue(rooms >= before, persons + " Personen");
            before = rooms;
        }
    }

    @Test
    @DisplayName("Tueren und Fackeln haben eine Wand, an der sie halten")
    void attachable() {
        for (int persons = 1; persons <= Design.MOST; persons++) {
            Blueprint plan = Design.house(persons).withWood("oak");
            for (Blueprint.Step step : plan.order()) {
                Attach attach = Attach.of(step.block());
                if (attach == null) continue;
                String wall = plan.at(step.x() + attach.supportX(), step.y() + attach.supportY(),
                        step.z() + attach.supportZ());
                assertNotNull(wall, step.toString());
                assertTrue(!Blueprint.open(wall), step + " haelt an " + wall);
            }
        }
    }

    @Test
    @DisplayName("der Name im Befehl laedt denselben Entwurf, Titel nennt die Personen")
    void byName() {
        Blueprint plan = Blueprint.load("fuer_2");
        assertEquals("Haus für 2 Personen", plan.title());
        assertEquals(Design.house(2).materials(), plan.materials());
        assertEquals("Hütte für 1 Person", Blueprint.load("fuer_1").title());
    }

    @Test
    @DisplayName("0 oder 7 Personen gibt es nicht")
    void limits() {
        assertThrows(IllegalArgumentException.class, () -> Design.house(0));
        assertThrows(IllegalArgumentException.class, () -> Blueprint.load("fuer_7"));
    }
}
