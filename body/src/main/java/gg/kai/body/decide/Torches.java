package gg.kai.body.decide;

import java.util.ArrayList;
import java.util.List;

/** B14: Moeglichst wenige Fackeln fuer eine Flaeche. Eine Fackel gibt Licht 14, je Schritt eins weniger. */
public final class Torches {
    /**
     * Seit 1.18 entstehen Monster in der Oberwelt nur bei Blocklicht 0, hell genug ist also 1. Von 14 bis 1 sind es
     * 13 Schritte.
     */
    public static final int REACH = 13;

    /** Flaeche einer Raute: eine Fackel hellt 365 Felder auf, mehr geht mit einer nicht. */
    private static final int TILE = REACH * REACH + (REACH + 1) * (REACH + 1);

    private Torches() {
    }

    /**
     * Fackelstellen fuer eine Flaeche von width x depth Feldern, Ecke bei 0 0. Fackeln duerfen bis REACH Schritte
     * davor stehen, denn dort ist auch Boden.
     */
    public static List<int[]> place(int width, int depth) {
        List<int[]> best = null;
        int bestOutside = Integer.MAX_VALUE;
        int bestDarkest = 0;
        for (int residue = 0; residue < TILE; residue++) {
            List<int[]> spots = tiling(width, depth, residue);
            if (spots.isEmpty()) continue;
            int[][] cover = new int[width][depth];
            for (int[] spot : spots) cover(cover, spot[0], spot[1], 1);
            List<int[]> keep = new ArrayList<>();
            for (int[] spot : spots) {
                if (needed(cover, spot[0], spot[1])) {
                    keep.add(spot);
                } else {
                    cover(cover, spot[0], spot[1], -1);
                }
            }
            if (!allLit(cover)) continue;
            int outside = 0;
            for (int[] spot : keep) {
                if (spot[0] < 0 || spot[0] >= width || spot[1] < 0 || spot[1] >= depth) outside++;
            }
            // Bei gleich vielen Fackeln: weniger ausserhalb, dann das dunkelste Feld so hell wie moeglich.
            int darkest = darkest(keep, width, depth);
            if (best == null || keep.size() < best.size() || (keep.size() == best.size() && (outside < bestOutside
                    || (outside == bestOutside && darkest > bestDarkest)))) {
                best = keep;
                bestOutside = outside;
                bestDarkest = darkest;
            }
        }
        return best == null ? List.of() : best;
    }

    /** Licht, das bei x z ankommt, null wenn keine Fackel in Reichweite ist. */
    public static int light(List<int[]> torches, int x, int z) {
        int best = 0;
        for (int[] torch : torches) {
            int there = 14 - (Math.abs(torch[0] - x) + Math.abs(torch[1] - z));
            if (there > best) best = there;
        }
        return best;
    }

    /** Licht am dunkelsten Feld der Flaeche. */
    private static int darkest(List<int[]> torches, int width, int depth) {
        int darkest = 14;
        for (int x = 0; x < width; x++) {
            for (int z = 0; z < depth; z++) darkest = Math.min(darkest, light(torches, x, z));
        }
        return darkest;
    }

    /**
     * Fackeln im Rautenmuster: Versatz (13, 14) und (14, -13) kacheln die Ebene lueckenlos mit Rauten der
     * Reichweite 13.
     * residue waehlt, wo das Muster liegt.
     */
    private static List<int[]> tiling(int width, int depth, int residue) {
        List<int[]> spots = new ArrayList<>();
        for (int x = -REACH; x < width + REACH; x++) {
            for (int z = -REACH; z < depth + REACH; z++) {
                if (Math.floorMod(REACH * x + (REACH + 1) * z, TILE) != residue) continue;
                if (distance(width, depth, x, z) <= REACH) spots.add(new int[]{x, z});
            }
        }
        return spots;
    }

    /** Wie weit der Punkt ausserhalb der Flaeche liegt, in Schritten. */
    private static int distance(int width, int depth, int x, int z) {
        int dx = Math.max(0, Math.max(-x, x - (width - 1)));
        int dz = Math.max(0, Math.max(-z, z - (depth - 1)));
        return dx + dz;
    }

    /** Zaehlt die Fackel auf die Felder in Reichweite an oder ab. */
    private static void cover(int[][] cover, int tx, int tz, int by) {
        int depth = cover[0].length;
        for (int x = Math.max(0, tx - REACH); x < Math.min(cover.length, tx + REACH + 1); x++) {
            int rest = REACH - Math.abs(x - tx);
            for (int z = Math.max(0, tz - rest); z <= Math.min(depth - 1, tz + rest); z++) cover[x][z] += by;
        }
    }

    /** Braucht die Flaeche diese Fackel noch, also ist irgendein Feld nur von ihr hell? */
    private static boolean needed(int[][] cover, int tx, int tz) {
        int depth = cover[0].length;
        for (int x = Math.max(0, tx - REACH); x < Math.min(cover.length, tx + REACH + 1); x++) {
            int rest = REACH - Math.abs(x - tx);
            for (int z = Math.max(0, tz - rest); z <= Math.min(depth - 1, tz + rest); z++) {
                if (cover[x][z] <= 1) return true;
            }
        }
        return false;
    }

    private static boolean allLit(int[][] cover) {
        for (int[] row : cover) {
            for (int count : row) if (count == 0) return false;
        }
        return true;
    }
}
