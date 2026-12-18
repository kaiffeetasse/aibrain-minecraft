package adris.altoclef.tasks.resources;

import adris.altoclef.AltoClef;
import adris.altoclef.TaskCatalogue;
import adris.altoclef.tasks.construction.DestroyBlockTask;
import adris.altoclef.tasks.construction.PlaceBlockTask;
import adris.altoclef.tasks.movement.GetToBlockTask;
import adris.altoclef.tasks.movement.PickupDroppedItemTask;
import adris.altoclef.tasksystem.Task;
import adris.altoclef.util.helpers.LookHelper;
import gg.kai.body.Forester;
import gg.kai.body.decide.Forest;
import java.util.Comparator;
import java.util.HashSet;
import java.util.Map;
import java.util.Optional;
import java.util.Set;
import net.minecraft.block.Block;
import net.minecraft.item.Item;
import net.minecraft.registry.Registries;
import net.minecraft.util.Identifier;
import net.minecraft.util.math.BlockPos;
import net.minecraft.util.math.Vec3d;

/**
 * B4: setzt an jeden Stumpf, den er gefaellt hat, einen Setzling. Fehlt einer, holt er ihn aus dem Laub.
 * Laub bricht er nur, wo er hinlangt: erst was am Boden liegt, dann was in Reichweite haengt, dann geht er zum
 * naechsten Stumpf, denn dort haengt die Krone noch. Erst wenn nirgends mehr Laub erreichbar ist, sucht AltoClef.
 */
public class ReplantTask extends Task {
    /** So weit sammelt er heruntergefallene Setzlinge auf. */
    private static final double DROPS = 24;
    private static final int REACH = 5;
    /** Stuempfe, an denen er schon stand und kein Laub mehr erreichte. */
    private final Set<BlockPos> tried = new HashSet<>();

    @Override
    protected void onStart() {
        tried.clear();
    }

    @Override
    protected Task onTick() {
        AltoClef mod = AltoClef.getInstance();
        Vec3d me = mod.getPlayer().getPos();
        Map<BlockPos, Item> open = Forester.open(mod.getWorld(), me);
        var next = open.entrySet().stream().min(Comparator.comparingDouble(e -> e.getKey().getSquaredDistance(me)));
        if (next.isEmpty()) return null;
        BlockPos pos = next.get().getKey();
        Item sapling = next.get().getValue();
        if (mod.getItemStorage().hasItem(sapling)) {
            setDebugState("Pflanzt bei " + pos.toShortString() + ", noch " + open.size());
            return new PlaceBlockTask(pos, Block.getBlockFromItem(sapling));
        }
        String name = Registries.ITEM.getId(sapling).getPath();
        var drop = mod.getEntityTracker().getClosestItemDrop(sapling);
        if (drop.isPresent() && drop.get().getPos().isInRange(me, DROPS)) {
            setDebugState("Hebt " + name + " auf");
            return new PickupDroppedItemTask(sapling, mod.getItemStorage().getItemCount(sapling) + 1);
        }
        Optional<BlockPos> leaf = leafInReach(mod, sapling);
        if (leaf.isPresent()) {
            setDebugState("Bricht Laub bei " + leaf.get().toShortString() + " fuer " + name);
            return new DestroyBlockTask(leaf.get());
        }
        var stump = open.keySet().stream().filter(p -> !tried.contains(p))
                .min(Comparator.comparingDouble(p -> p.getSquaredDistance(me)));
        if (stump.isPresent()) {
            if (stump.get().isWithinDistance(me, 1.5)) {
                tried.add(stump.get());
            } else {
                setDebugState("Geht unter die Krone bei " + stump.get().toShortString());
                return new GetToBlockTask(stump.get());
            }
        }
        setDebugState("Holt " + name + " fuer " + pos.toShortString());
        return TaskCatalogue.getItemTask(sapling, 1);
    }

    /** Das naechste passende Laub, das er von hier aus trifft, ohne zu laufen. */
    private static Optional<BlockPos> leafInReach(AltoClef mod, Item sapling) {
        String leaves = Forest.leaves(Registries.ITEM.getId(sapling).getPath());
        if (leaves == null) return Optional.empty();
        Block block = Registries.BLOCK.get(Identifier.ofVanilla(leaves));
        BlockPos at = mod.getPlayer().getBlockPos();
        Vec3d eye = mod.getPlayer().getEyePos();
        return BlockPos.stream(at.add(-REACH, -2, -REACH), at.add(REACH, REACH + 1, REACH))
                .filter(p -> mod.getWorld().getBlockState(p).isOf(block))
                .map(BlockPos::toImmutable)
                .sorted(Comparator.comparingDouble(p -> p.toCenterPos().squaredDistanceTo(eye)))
                .filter(p -> LookHelper.getReach(p).isPresent())
                .findFirst();
    }

    @Override
    protected void onStop(Task interruptTask) {
    }

    @Override
    public boolean isFinished() {
        return AltoClef.inGame() && Forester.open(AltoClef.getInstance().getWorld(), AltoClef.getInstance().getPlayer().getPos()).isEmpty();
    }

    @Override
    protected boolean isEqual(Task other) {
        return other instanceof ReplantTask;
    }

    @Override
    protected String toDebugString() {
        return "Pflanzt nach";
    }
}
