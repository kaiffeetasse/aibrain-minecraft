package gg.kai.body;

import adris.altoclef.AltoClef;
import adris.altoclef.eventbus.EventBus;
import adris.altoclef.eventbus.events.BlockBrokenEvent;
import gg.kai.body.decide.Forest;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.stream.Collectors;
import net.minecraft.item.Item;
import net.minecraft.registry.Registries;
import net.minecraft.registry.RegistryKey;
import net.minecraft.registry.tag.BlockTags;
import net.minecraft.util.Identifier;
import net.minecraft.util.math.BlockPos;
import net.minecraft.util.math.Vec3d;
import net.minecraft.world.World;

/** B4: merkt sich jeden Baumstumpf, den der Bot faellt. Dort pflanzt er spaeter nach. */
public final class Forester {
    /** Weiter weg laeuft er fuer einen Setzling nicht zurueck. */
    private static final double RANGE = 128;
    private static final Map<BlockPos, Stump> STUMPS = new ConcurrentHashMap<>();

    private record Stump(Item sapling, RegistryKey<World> dimension) {
    }

    private Forester() {
    }

    public static void watch() {
        EventBus.subscribe(BlockBrokenEvent.class, evt -> {
            if (!AltoClef.inGame() || evt.player != AltoClef.getInstance().getPlayer()) return;
            World world = evt.player.getWorld();
            String log = Registries.BLOCK.getId(evt.blockState.getBlock()).getPath();
            String below = Registries.BLOCK.getId(world.getBlockState(evt.blockPos.down()).getBlock()).getPath();
            if (Forest.stump(log, below)) {
                Item sapling = Registries.ITEM.get(Identifier.ofVanilla(Forest.sapling(log)));
                STUMPS.put(evt.blockPos.toImmutable(), new Stump(sapling, world.getRegistryKey()));
            }
        });
    }

    /**
     * Was hier in der Naehe noch fehlt. Wo schon ein Setzling oder ein Baum steht, oder sonst etwas, ist erledigt.
     */
    public static Map<BlockPos, Item> open(World world, Vec3d near) {
        STUMPS.entrySet().removeIf(e -> e.getValue().dimension() == world.getRegistryKey()
                && (!world.getBlockState(e.getKey()).isReplaceable() || world.getBlockState(e.getKey()).isIn(BlockTags.SAPLINGS)));
        return STUMPS.entrySet().stream()
                .filter(e -> e.getValue().dimension() == world.getRegistryKey()
                        && e.getKey().toCenterPos().squaredDistanceTo(near) < RANGE * RANGE)
                .collect(Collectors.toMap(Map.Entry::getKey, e -> e.getValue().sapling()));
    }
}
