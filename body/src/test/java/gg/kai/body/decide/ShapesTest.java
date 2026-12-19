package gg.kai.body.decide;

import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.List;
import org.junit.jupiter.api.Test;

class ShapesTest {
    @Test
    void wallIsLengthTimesHeight() {
        List<int[]> wall = Shapes.wall(5, 2);
        assertEquals(10, wall.size());
        assertEquals(5, wall.stream().map(p -> p[0]).distinct().count());
        assertEquals(2, wall.stream().map(p -> p[1]).distinct().count());
    }

    @Test
    void bridgeTakesNearestWaterCellsUpToMaterial() {
        List<int[]> water = List.of(new int[]{4, 0}, new int[]{5, 0}, new int[]{4, 1}, new int[]{9, 9});
        List<int[]> picked = Shapes.bridge(water, 3, 0, 0);
        assertEquals(3, picked.size());
        assertEquals(List.of("4,0", "4,1", "5,0"),
                picked.stream().map(p -> p[0] + "," + p[1]).toList());
    }
}
