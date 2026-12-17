package gg.kai.body.decide;

import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Deque;
import java.util.List;

/** B11.3: Ist das ein Haus? Boden, Waende, Dach, Tuer, Licht, nichts schwebt. Leere Liste heisst ja. */
public final class HouseCheck {
    private static final int TORCH = 14;

    private HouseCheck() {
    }

    public static List<String> problems(Blueprint plan) {
        Space space = new Space(plan);
        List<String> problems = new ArrayList<>();
        int rooms = 0;
        String floor = null, wall = null, roof = null;
        for (int y = 0; y < plan.height(); y++) {
            for (int z = 0; z < plan.length(); z++) {
                for (int x = 0; x < plan.width(); x++) {
                    if (!space.inside(x, y, z)) continue;
                    rooms++;
                    if (y == 0 && floor == null) floor = "Boden fehlt bei " + x + " " + y + " " + z;
                    if (space.outside(x, y + 1, z) && roof == null) roof = "Dach offen bei " + x + " " + y + " " + z;
                    for (int[] side : Space.SIDES) {
                        if (side[1] == 0 && space.outside(x + side[0], y, z + side[2]) && wall == null) {
                            wall = "Wand offen bei " + x + " " + y + " " + z;
                        }
                    }
                }
            }
        }
        if (rooms == 0) return List.of("kein Innenraum");
        for (String problem : new String[]{floor, wall, roof}) if (problem != null) problems.add(problem);
        if (!door(space)) problems.add("keine Tür von außen nach innen");
        int dark = dark(space);
        if (dark > 0) problems.add("innen dunkel: " + dark + " Felder ohne Licht");
        int floating = floating(space);
        if (floating > 0) problems.add("schwebt: " + floating + " Blöcke ohne Halt");
        return problems;
    }

    private static boolean door(Space space) {
        Blueprint plan = space.plan;
        for (int y = 0; y + 1 < plan.height(); y++) {
            for (int z = 0; z < plan.length(); z++) {
                for (int x = 0; x < plan.width(); x++) {
                    String lower = plan.at(x, y, z), upper = plan.at(x, y + 1, z);
                    if (lower == null || upper == null || !Blueprint.id(lower).endsWith("_door")
                            || !lower.contains("half=lower") || !upper.contains("half=upper")) continue;
                    for (int[] side : new int[][]{{1, 0}, {0, 1}}) {
                        for (int sign : new int[]{1, -1}) {
                            int ix = x + side[0] * sign, iz = z + side[1] * sign;
                            int ox = x - side[0] * sign, oz = z - side[1] * sign;
                            if (space.inside(ix, y, iz) && space.outside(ox, y, oz)) return true;
                        }
                    }
                }
            }
        }
        return false;
    }

    /** Licht breitet sich durch den Innenraum aus, je Schritt eine Stufe weniger. */
    private static int dark(Space space) {
        Blueprint plan = space.plan;
        int[][][] level = new int[plan.height()][plan.length()][plan.width()];
        Deque<int[]> todo = new ArrayDeque<>();
        for (int y = 0; y < plan.height(); y++) {
            for (int z = 0; z < plan.length(); z++) {
                for (int x = 0; x < plan.width(); x++) {
                    String block = plan.at(x, y, z);
                    if (block != null && Blueprint.light(block)) {
                        level[y][z][x] = TORCH;
                        todo.add(new int[]{x, y, z});
                    }
                }
            }
        }
        while (!todo.isEmpty()) {
            int[] at = todo.poll();
            int next = level[at[1]][at[2]][at[0]] - 1;
            for (int[] side : Space.SIDES) {
                int x = at[0] + side[0], y = at[1] + side[1], z = at[2] + side[2];
                if (next > 0 && space.inside(x, y, z) && level[y][z][x] < next) {
                    level[y][z][x] = next;
                    todo.add(new int[]{x, y, z});
                }
            }
        }
        int dark = 0;
        for (int y = 0; y < plan.height(); y++) {
            for (int z = 0; z < plan.length(); z++) {
                for (int x = 0; x < plan.width(); x++) if (space.inside(x, y, z) && level[y][z][x] == 0) dark++;
            }
        }
        return dark;
    }

    /** Jeder Block haengt ueber Nachbarn am Boden, also an der untersten Schicht. */
    private static int floating(Space space) {
        Blueprint plan = space.plan;
        boolean[][][] held = new boolean[plan.height()][plan.length()][plan.width()];
        Deque<int[]> todo = new ArrayDeque<>();
        for (int z = 0; z < plan.length(); z++) {
            for (int x = 0; x < plan.width(); x++) {
                if (space.filled(x, 0, z)) {
                    held[0][z][x] = true;
                    todo.add(new int[]{x, 0, z});
                }
            }
        }
        while (!todo.isEmpty()) {
            int[] at = todo.poll();
            for (int[] side : Space.SIDES) {
                int x = at[0] + side[0], y = at[1] + side[1], z = at[2] + side[2];
                if (plan.inside(x, y, z) && !held[y][z][x] && space.filled(x, y, z)) {
                    held[y][z][x] = true;
                    todo.add(new int[]{x, y, z});
                }
            }
        }
        int floating = 0;
        for (int y = 0; y < plan.height(); y++) {
            for (int z = 0; z < plan.length(); z++) {
                for (int x = 0; x < plan.width(); x++) if (space.filled(x, y, z) && !held[y][z][x]) floating++;
            }
        }
        return floating;
    }
}
