package gg.kai.body.decide;

import java.util.ArrayDeque;
import java.util.Deque;

/** Innen und aussen in einem Bauplan. Innen ist jede ausdruecklich leere Zelle ("."). */
final class Space {
    static final int[][] SIDES = {{1, 0, 0}, {-1, 0, 0}, {0, 0, 1}, {0, 0, -1}, {0, 1, 0}, {0, -1, 0}};

    final Blueprint plan;
    /** Aussen: offen, nicht innen und von einer Seite oder von oben erreichbar. Unten liegt der Boden. */
    final boolean[][][] outside;

    Space(Blueprint plan) {
        this.plan = plan;
        outside = new boolean[plan.height()][plan.length()][plan.width()];
        Deque<int[]> todo = new ArrayDeque<>();
        for (int y = 0; y < plan.height(); y++) {
            for (int z = 0; z < plan.length(); z++) {
                for (int x = 0; x < plan.width(); x++) {
                    boolean edge = x == 0 || z == 0 || x == plan.width() - 1 || z == plan.length() - 1
                            || y == plan.height() - 1;
                    if (edge) visit(x, y, z, todo);
                }
            }
        }
        while (!todo.isEmpty()) {
            int[] at = todo.poll();
            for (int[] side : SIDES) visit(at[0] + side[0], at[1] + side[1], at[2] + side[2], todo);
        }
    }

    private void visit(int x, int y, int z, Deque<int[]> todo) {
        if (!plan.inside(x, y, z) || outside[y][z][x] || inside(x, y, z) || !Blueprint.open(plan.at(x, y, z))) return;
        outside[y][z][x] = true;
        todo.add(new int[]{x, y, z});
    }

    boolean inside(int x, int y, int z) {
        return Blueprint.AIR.equals(plan.at(x, y, z));
    }

    /** Ausserhalb des Plans an den Seiten und oben ist aussen, darunter liegt Boden. */
    boolean outside(int x, int y, int z) {
        if (y < 0) return false;
        if (!plan.inside(x, y, z)) return true;
        return outside[y][z][x];
    }

    boolean filled(int x, int y, int z) {
        String block = plan.at(x, y, z);
        return block != null && !block.equals(Blueprint.AIR);
    }
}
