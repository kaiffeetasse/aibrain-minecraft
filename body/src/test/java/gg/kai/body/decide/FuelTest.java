package gg.kai.body.decide;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.List;
import org.junit.jupiter.api.Test;

class FuelTest {
    private static final double PLANK_OPS = 1.5;

    @Test
    void noFuelIsNoChoice() {
        assertEquals(-1, Fuel.pick(List.of(), 2.0));
    }

    @Test
    void coalWinsOverALargeStackOfPlanks() {
        assertEquals(0, Fuel.pick(List.of(new Fuel.Stack("coal", 1, 8.0),
                                         new Fuel.Stack("oak_planks", 8, PLANK_OPS)), 2.0));
    }

    @Test
    void planksOnlyCoverAShortSmelt() {
        assertEquals(1, Fuel.pick(List.of(new Fuel.Stack("coal", 0, 8.0),
                                         new Fuel.Stack("oak_planks", 2, PLANK_OPS)), 2.0));
    }

    @Test
    void aCloserSmallStackBeatsAnOverflowingOne() {
        assertEquals(1, Fuel.pick(List.of(new Fuel.Stack("coal", 1, 8.0),
                                         new Fuel.Stack("oak_planks", 2, PLANK_OPS)), 2.0));
    }

    @Test
    void logsAndPlanksAreWoodFuel() {
        assertTrue(Fuel.isWood("oak_planks"));
        assertTrue(Fuel.isWood("spruce_log"));
        assertTrue(Fuel.isWood("warped_stem"));
        assertFalse(Fuel.isWood("coal"));
        assertFalse(Fuel.isWood("iron_pickaxe"));
    }
}
