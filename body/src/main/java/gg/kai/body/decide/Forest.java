package gg.kai.body.decide;

import java.util.Map;
import java.util.Set;

/** B4: Wo ein Baum stand, kommt ein Setzling hin. */
public final class Forest {
    private static final Map<String, String> SAPLING = Map.of("oak_log", "oak_sapling", "spruce_log", "spruce_sapling",
            "birch_log", "birch_sapling", "jungle_log", "jungle_sapling", "acacia_log", "acacia_sapling",
            "dark_oak_log", "dark_oak_sapling", "cherry_log", "cherry_sapling", "mangrove_log", "mangrove_propagule");
    /** Darauf waechst ein Setzling. */
    private static final Set<String> SOIL = Set.of("dirt", "grass_block", "podzol", "coarse_dirt", "rooted_dirt",
            "mycelium", "moss_block", "mud", "muddy_mangrove_roots");

    private Forest() {
    }

    /** Der Setzling zu diesem Stamm. null: keiner, etwa bei entrindetem Holz oder Pilzstaemmen im Nether. */
    public static String sapling(String log) {
        return SAPLING.get(log);
    }

    /** Aus welchem Laub dieser Setzling faellt. null: aus keinem. */
    public static String leaves(String sapling) {
        return SAPLING.entrySet().stream().filter(e -> e.getValue().equals(sapling))
                .map(e -> e.getKey().replace("_log", "_leaves")).findFirst().orElse(null);
    }

    /**
     * War das der unterste Stamm eines Baums? Nur dann gehoert hier ein Setzling hin.
     * @param below der Block darunter
     */
    public static boolean stump(String log, String below) {
        return sapling(log) != null && SOIL.contains(below);
    }
}
