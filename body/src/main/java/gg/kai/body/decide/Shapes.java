package gg.kai.body.decide;

import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;

/** B12.3: einfache Formen als Blocklisten. Mauer: Laenge x Hoehe, Bruecke: naechste Wasserfelder bis das Material reicht. */
public final class Shapes {
    private Shapes() {
    }

    public static List<int[]> wall(int length, int height) {
        List<int[]> cells = new ArrayList<>();
        for (int y = 0; y < height; y++) {
            for (int x = 0; x < length; x++) cells.add(new int[]{x, y, 0});
        }
        return cells;
    }

    public static List<int[]> bridge(List<int[]> cells, int max, int px, int pz) {
        List<int[]> sorted = new ArrayList<>(cells);
        sorted.sort(Comparator.comparingLong(p -> {
            long dx = p[0] - px, dz = p[1] - pz;
            return dx * dx + dz * dz;
        }));
        return new ArrayList<>(sorted.subList(0, Math.min(Math.max(0, max), sorted.size())));
    }
}
