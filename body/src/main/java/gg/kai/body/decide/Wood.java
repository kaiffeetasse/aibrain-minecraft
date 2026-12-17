package gg.kai.body.decide;

import java.util.List;
import java.util.Map;

/** B11: Welche Holzart? Was er schon dabeihat, sonst was in der Naehe waechst, sonst Eiche. */
public final class Wood {
    public static final List<String> KINDS =
            List.of("oak", "spruce", "birch", "jungle", "acacia", "dark_oak", "mangrove", "cherry");

    private Wood() {
    }

    /**
     * @param inventory Gegenstaende im Inventar, etwa "spruce_log" oder "oak_planks"
     * @param nearbyLogs Staemme in der Umgebung, etwa "birch_log"
     */
    public static String choose(Map<String, Integer> inventory, Map<String, Integer> nearbyLogs) {
        String best = null;
        int most = 0;
        for (String kind : KINDS) { // in Brettern gezaehlt: ein Stamm gibt vier
            int planks = inventory.getOrDefault(kind + "_log", 0) * 4 + inventory.getOrDefault(kind + "_planks", 0);
            if (planks > most) {
                best = kind;
                most = planks;
            }
        }
        if (best != null) return best;
        for (String kind : KINDS) {
            int logs = nearbyLogs.getOrDefault(kind + "_log", 0);
            if (logs > most) {
                best = kind;
                most = logs;
            }
        }
        return best != null ? best : "oak";
    }
}
