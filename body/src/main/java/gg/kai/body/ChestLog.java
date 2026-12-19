package gg.kai.body;

import java.util.LinkedHashMap;
import java.util.Map;
import net.minecraft.util.math.BlockPos;

/** B9.3/B8.3: Inhalt der zuletzt angesehenen oder sortierten Truhe, fuer das Gehirn. */
public final class ChestLog {
    private static volatile String lastKind = "";
    private static volatile BlockPos lastPos;
    private static volatile Map<String, Integer> lastItems = Map.of();

    private ChestLog() {
    }

    public static void record(String kind, BlockPos pos, Map<String, Integer> items) {
        if (kind == null || pos == null || items == null) return;
        lastKind = kind;
        lastPos = pos.toImmutable();
        lastItems = new LinkedHashMap<>(items);
    }

    public static String lastKind() {
        return lastKind;
    }

    public static BlockPos lastPos() {
        return lastPos;
    }

    public static Map<String, Integer> lastItems() {
        return lastItems;
    }
}
