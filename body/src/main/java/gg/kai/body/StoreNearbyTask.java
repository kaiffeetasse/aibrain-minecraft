package gg.kai.body;

import adris.altoclef.AltoClef;
import adris.altoclef.TaskCatalogue;
import adris.altoclef.tasks.construction.PlaceBlockNearbyTask;
import adris.altoclef.tasks.container.ContainerStoredTracker;
import adris.altoclef.tasks.container.StoreInContainerTask;
import adris.altoclef.tasksystem.Task;
import adris.altoclef.trackers.storage.ContainerCache;
import adris.altoclef.util.ItemTarget;
import adris.altoclef.util.helpers.WorldHelper;
import adris.altoclef.util.slots.ChestSlot;
import gg.kai.body.decide.Chests;
import java.util.Optional;
import net.minecraft.block.Blocks;
import net.minecraft.item.Items;
import net.minecraft.util.math.BlockPos;
import net.minecraft.util.math.Vec3d;

/**
 * B20.3: Sachen in eine Truhe legen. Zuerst eine in der Naehe, in die er darf (selbst gesetzt oder freigegeben), sonst
 * baut er eine. Geht dabei Holz fuer die Truhe drauf, das er ablegen soll, holt er es vorher nach.
 *
 * Die Stelle merkt er sich selbst. AltoClefs StoreInAnyContainerTask sucht die eben gesetzte Truhe mit dem BlockScanner,
 * der sie erst Sekunden spaeter kennt; bis dahin lief er los und holte Holz fuer die naechste.
 */
public class StoreNearbyTask extends Task {
    private static BlockPos lastStored;
    private static int lastCount;

    private final ItemTarget target;
    // Nur Truhenfaecher. Das Holz im Raster der Werkbank zaehlte sonst auch, und er war fertig, bevor etwas in der Truhe lag.
    private final ContainerStoredTracker stored = new ContainerStoredTracker(ChestSlot.class::isInstance);
    private BlockPos spot;
    private PlaceBlockNearbyTask placing;
    private StoreInContainerTask storing;

    public StoreNearbyTask(ItemTarget target) {
        this.target = target;
    }

    /** Wohin er zuletzt etwas gelegt hat, fuer das Gehirn. */
    public static Optional<BlockPos> lastStored() {
        return Optional.ofNullable(lastStored);
    }

    /** Wie viel er dabei in die Truhe gelegt hat, gezaehlt in ihren Faechern. */
    public static int lastCount() {
        return lastCount;
    }

    /** Nach dem Ablegen aufrufen. Abgebrochen zaehlt nicht. */
    public void remember() {
        if (!isFinished()) return;
        lastStored = spot;
        lastCount = stored.getStoredCount(target.getMatches());
    }

    private int left() {
        return target.getTargetCount() - stored.getStoredCount(target.getMatches());
    }

    @Override
    protected void onStart() {
        // Alles andere bleibt: nach einem Kampf dazwischen geht es weiter, statt Abgelegtes noch einmal zu sammeln.
        stored.startTracking();
    }

    @Override
    protected Task onTick() {
        AltoClef mod = AltoClef.getInstance();
        if (spot != null && mod.getChunkTracker().isChunkLoaded(spot) && !usable(mod, spot)) {
            spot = null; // voll oder abgebaut
            storing = null;
        }
        if (spot == null) spot = known(mod);
        if (spot == null) {
            if (placing != null && placing.isFinished()) {
                spot = placing.getPlaced();
                placing = null;
            } else if (!mod.getItemStorage().hasItem(Items.CHEST)) {
                setDebugState("Keine Truhe in der Naehe, baut eine");
                return TaskCatalogue.getItemTask(Items.CHEST, 1);
            } else if (mod.getItemStorage().getItemCount(target) < left()) {
                setDebugState("Holt nach, was fuer die Truhe draufging");
                return TaskCatalogue.getItemTask(new ItemTarget(target, left()));
            } else {
                setDebugState("Stellt eine Truhe hin");
                if (placing == null) {
                    placing = new PlaceBlockNearbyTask(
                            pos -> WorldHelper.isAir(pos.up()) || WorldHelper.canBreak(pos.up()), Blocks.CHEST);
                }
                return placing;
            }
        }
        if (storing == null) storing = new StoreInContainerTask(spot, false, new ItemTarget(target, left()));
        setDebugState("Legt ab bei " + spot.toShortString());
        return storing;
    }

    /** Die naechste eigene oder freigegebene Truhe, zu der sich der Weg lohnt und in die noch etwas passt. */
    private static BlockPos known(AltoClef mod) {
        Vec3d here = mod.getPlayer().getPos();
        BlockPos best = null;
        for (BlockPos pos : ChestGuard.ours(mod)) {
            if (!Chests.worthWalking(pos.getX() + 0.5 - here.x, pos.getY() - here.y, pos.getZ() + 0.5 - here.z)) continue;
            if (!usable(mod, pos)) continue;
            if (best == null || pos.getSquaredDistance(here) < best.getSquaredDistance(here)) best = pos;
        }
        return best;
    }

    private static boolean usable(AltoClef mod, BlockPos pos) {
        return ChestGuard.isChest(mod.getWorld(), pos)
                && !mod.getItemStorage().getContainerAtPosition(pos).map(ContainerCache::isFull).orElse(false);
    }

    @Override
    public boolean isFinished() {
        return left() <= 0;
    }

    @Override
    protected void onStop(Task interruptTask) {
        stored.stopTracking();
    }

    @Override
    protected boolean isEqual(Task other) {
        return other instanceof StoreNearbyTask task && task.target.equals(target);
    }

    @Override
    protected String toDebugString() {
        return "Legt in eine Truhe: " + target;
    }
}
