package gg.kai.body.decide;

import java.util.ArrayList;
import java.util.List;
import java.util.Set;
import java.util.TreeSet;

/**
 * B11.5: die messbaren Bauregeln aus docs/GAME_KNOWLEDGE.md. Leere Liste heisst: sieht ordentlich aus.
 * Die Verteilung 60/30/10 ist noch nicht gemessen. Unter einem offenen Dachstuhl gilt die Wandhoehe als Deckenhoehe.
 */
public final class Beauty {
    private static final Set<String> GROUND = Set.of("dirt", "grass_block", "coarse_dirt", "rooted_dirt", "sand", "red_sand");

    private Beauty() {
    }

    public static List<String> problems(Blueprint plan) {
        Space space = new Space(plan);
        List<String> problems = new ArrayList<>();
        int x0 = Integer.MAX_VALUE, x1 = -1, z0 = Integer.MAX_VALUE, z1 = -1;
        for (int y = 0; y < plan.height(); y++) {
            for (int z = 0; z < plan.length(); z++) {
                for (int x = 0; x < plan.width(); x++) {
                    if (!space.inside(x, y, z)) continue;
                    x0 = Math.min(x0, x - 1);
                    x1 = Math.max(x1, x + 1);
                    z0 = Math.min(z0, z - 1);
                    z1 = Math.max(z1, z + 1);
                }
            }
        }
        if (x1 < 0) return List.of("kein Innenraum");
        Ring ring = new Ring(plan, space, x0, x1, z0, z1);
        int wall = ring.wallTop();
        if (wall < 1) return List.of("keine Wand");

        if ((x1 - x0) % 2 != 0 || (z1 - z0) % 2 != 0) {
            problems.add("Breite gerade: " + (x1 - x0 + 1) + " x " + (z1 - z0 + 1) + ", Tür und First sitzen nicht mittig");
        }
        if (wall < 3 || wall > 4) problems.add("Wandhöhe innen " + wall + ", besser 3 bis 4");
        int top = 0;
        for (int y = 0; y < plan.height(); y++) {
            for (int z = 0; z < plan.length(); z++) {
                for (int x = 0; x < plan.width(); x++) if (space.filled(x, y, z)) top = y;
            }
        }
        double roof = (double) (top - wall) / wall;
        if (roof < 0.5 || roof > 1.5) problems.add("Dachhöhe " + (top - wall) + " bei Wandhöhe " + wall);
        for (int side = 0; side < 4; side++) {
            if (!ring.overhang(side, wall)) problems.add("kein Überstand am Dach nach " + Ring.NAMES[side]);
        }

        Set<String> outer = new TreeSet<>();
        for (int y = 0; y < plan.height(); y++) {
            for (int z = 0; z < plan.length(); z++) {
                for (int x = 0; x < plan.width(); x++) {
                    String block = plan.at(x, y, z);
                    if (block == null || block.equals(Blueprint.AIR)) continue;
                    if (GROUND.contains(Blueprint.id(block))) problems.add("Erde, Gras oder Sand im Bau bei " + x + " " + y + " " + z);
                    if (Blueprint.id(block).endsWith("torch")) continue;
                    for (int[] side : Space.SIDES) {
                        if (space.outside(x + side[0], y + side[1], z + side[2])) outer.add(Blueprint.id(block));
                    }
                }
            }
        }
        if (outer.size() < 3 || outer.size() > 6) problems.add(outer.size() + " Baustoffe außen, besser 3 bis 6: " + outer);

        int facade = 0, panes = 0;
        for (Ring.Cell cell : ring.facade()) {
            if (cell.block() == null || cell.block().equals(Blueprint.AIR) || Blueprint.roofish(cell.block())
                    || Blueprint.id(cell.block()).endsWith("_door")) continue;
            facade++;
            if (Blueprint.id(cell.block()).endsWith("_pane")) {
                panes++;
                if (cell.corner()) problems.add("Fenster an der Ecke bei " + cell.x() + " " + cell.y() + " " + cell.z());
            }
        }
        double share = facade == 0 ? 0 : (double) panes / facade;
        if (share < 0.1 || share > 0.3) problems.add("Fenster " + Math.round(share * 100) + " % der Wand, besser 10 bis 30 %");
        int smooth = ring.longestRun(wall);
        if (smooth > 5) problems.add("glatte Wand: " + smooth + " gleiche Blöcke in einer Reihe, höchstens 5");
        for (int side = 0; side < 4; side++) {
            int depth = ring.depthLevels(side, wall);
            if (depth < 3) problems.add("Tiefe nach " + Ring.NAMES[side] + ": " + depth + " Ebenen, besser 3");
        }
        return problems;
    }

    /** Der Wandring um den Innenraum. Seiten: 0 Westen, 1 Osten, 2 Norden, 3 Sueden. */
    private record Ring(Blueprint plan, Space space, int x0, int x1, int z0, int z1) {
        static final String[] NAMES = {"Westen", "Osten", "Norden", "Süden"};

        record Cell(int x, int y, int z, String block, boolean corner) {
        }

        boolean onRing(int x, int z) {
            boolean inX = x >= x0 && x <= x1, inZ = z >= z0 && z <= z1;
            return inX && inZ && (x == x0 || x == x1 || z == z0 || z == z1);
        }

        /** Hoechste Schicht, in der der Ring ganz aus Wand besteht und innen noch Raum ist. */
        int wallTop() {
            int top = 0;
            for (int y = 1; y < plan.height(); y++) {
                boolean room = false, closed = true;
                for (int z = z0; z <= z1; z++) {
                    for (int x = x0; x <= x1; x++) {
                        String block = plan.at(x, y, z);
                        if (onRing(x, z)) {
                            closed &= block != null && !block.equals(Blueprint.AIR) && !Blueprint.roofish(block);
                        } else {
                            room |= space.inside(x, y, z);
                        }
                    }
                }
                if (!closed || !room) break;
                top = y;
            }
            return top;
        }

        List<Cell> facade() {
            List<Cell> cells = new ArrayList<>();
            for (int y = 1; y < plan.height(); y++) {
                for (int z = z0; z <= z1; z++) {
                    for (int x = x0; x <= x1; x++) {
                        if (!onRing(x, z)) continue;
                        boolean corner = (x == x0 || x == x1) && (z == z0 || z == z1);
                        cells.add(new Cell(x, y, z, plan.at(x, y, z), corner));
                    }
                }
            }
            return cells;
        }

        /** Laengste Reihe gleicher Bloecke entlang einer Wand, Zustand mitgezaehlt. */
        int longestRun(int wall) {
            int longest = 0;
            for (int y = 1; y <= wall; y++) {
                for (int side = 0; side < 4; side++) {
                    String last = null;
                    int run = 0;
                    for (int[] at : along(side)) {
                        String block = plan.at(at[0], y, at[1]);
                        run = block != null && block.equals(last) ? run + 1 : 1;
                        last = block;
                        if (block != null) longest = Math.max(longest, run);
                    }
                }
            }
            return longest;
        }

        /** Ebenen einer Seite: vorgezogen (1, 2, ...), Wand (0), zurueckgesetzt (Scheibe, Tuer). */
        int depthLevels(int side, int wall) {
            Set<Double> levels = new TreeSet<>();
            int[] out = outward(side);
            for (int y = 1; y <= wall; y++) {
                for (int[] at : along(side)) {
                    Double level = null;
                    for (int d = Math.max(plan.width(), plan.length()); d >= 1 && level == null; d--) {
                        String block = plan.at(at[0] + out[0] * d, y, at[1] + out[1] * d);
                        if (block != null && !block.equals(Blueprint.AIR) && !Blueprint.id(block).endsWith("torch")) {
                            level = (double) d;
                        }
                    }
                    String own = plan.at(at[0], y, at[1]);
                    if (level == null && own != null && !own.equals(Blueprint.AIR)) level = Blueprint.thin(own) ? -0.5 : 0;
                    if (level != null) levels.add(level);
                }
            }
            return levels.size();
        }

        boolean overhang(int side, int wall) {
            int[] out = outward(side);
            for (int y = wall; y < plan.height(); y++) {
                for (int[] at : along(side)) {
                    if (space.filled(at[0] + out[0], y, at[1] + out[1])) return true;
                }
            }
            return false;
        }

        private int[] outward(int side) {
            return new int[][]{{-1, 0}, {1, 0}, {0, -1}, {0, 1}}[side];
        }

        private List<int[]> along(int side) {
            List<int[]> cells = new ArrayList<>();
            if (side < 2) {
                for (int z = z0; z <= z1; z++) cells.add(new int[]{side == 0 ? x0 : x1, z});
            } else {
                for (int x = x0; x <= x1; x++) cells.add(new int[]{x, side == 2 ? z0 : z1});
            }
            return cells;
        }
    }
}
