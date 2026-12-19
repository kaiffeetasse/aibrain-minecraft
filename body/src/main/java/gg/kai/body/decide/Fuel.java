package gg.kai.body.decide;

import java.util.List;

/** E2.3: Welchen Brennstoff nimmt er, wenn keine Kohle da ist? Holz, das nicht das Schmelzgut selbst ist. */
public final class Fuel {
    /** Ein Stapel im Inventar und wie viele Schmelzvorgaenge er liefert (Kohle 8, Bretter 1,5). */
    public record Stack(String name, int count, double perItem) {
        public double amount() {
            return Math.max(0, count) * perItem;
        }
    }

    private Fuel() {
    }

    public static boolean isWood(String itemPath) {
        return itemPath.endsWith("_planks") || itemPath.endsWith("_log") || itemPath.endsWith("_wood")
                || itemPath.endsWith("_stem") || itemPath.endsWith("_hyphae");
    }

    public static boolean enough(double available, double needed) {
        return available + 1e-9 >= needed;
    }

    /** Index des Stapels, der den Bedarf am knappsten deckt; -1, wenn keiner uebrig ist. */
    public static int pick(List<Stack> stacks, double needed) {
        int best = -1;
        double closest = Double.NEGATIVE_INFINITY;
        for (int i = 0; i < stacks.size(); i++) {
            Stack stack = stacks.get(i);
            if (stack.count() <= 0) continue;
            double delta = needed - stack.amount();
            if (best < 0 || (closest > 0 && delta < closest) || (delta < 0 && delta > closest)) {
                best = i;
                closest = delta;
            }
        }
        return best;
    }
}
