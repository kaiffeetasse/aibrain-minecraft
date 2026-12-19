package gg.kai.body;

import java.util.ArrayList;
import java.util.List;
import net.minecraft.util.math.BlockPos;

/** B12.3: was der letzte Mauer- oder Brueckenbefehl gesetzt hat. */
public final class BuiltLog {
    private static volatile String lastKind = "";
    private static volatile String lastItem = "";
    private static volatile List<BlockPos> lastBlocks = List.of();

    private BuiltLog() {
    }

    public static void record(String kind, String item, List<BlockPos> blocks) {
        if (kind == null || kind.isEmpty() || item == null || blocks == null || blocks.isEmpty()) return;
        lastKind = kind;
        lastItem = item;
        lastBlocks = List.copyOf(blocks);
    }

    public static String lastKind() {
        return lastKind;
    }

    public static String lastItem() {
        return lastItem;
    }

    public static List<BlockPos> lastBlocks() {
        return lastBlocks;
    }
}
