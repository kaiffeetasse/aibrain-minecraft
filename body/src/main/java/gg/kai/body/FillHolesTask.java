package gg.kai.body;

import adris.altoclef.AltoClef;
import adris.altoclef.tasks.construction.PlaceBlockTask;
import adris.altoclef.tasksystem.Task;
import java.util.ArrayList;
import java.util.List;
import net.minecraft.block.Block;
import net.minecraft.item.Item;
import net.minecraft.util.math.BlockPos;

/** B19.4: offene Bodenloecher in der Naehe mit einem Block zufuellen. */
public class FillHolesTask extends Task {
    private static final int RANGE = 10;
    private final Block block;
    private final Item item;
    private final List<BlockPos> holes = new ArrayList<>();
    private int filled;
    private boolean done;
    private BlockPos pending;

    public FillHolesTask(Block block, Item item) {
        this.block = block;
        this.item = item;
    }

    public int filled() {
        return filled;
    }

    @Override
    protected void onStart() {
        AltoClef mod = AltoClef.getInstance();
        holes.clear();
        filled = 0;
        done = false;
        pending = null;
        BlockPos at = mod.getPlayer().getBlockPos();
        int y = at.getY() - 1;
        for (int x = at.getX() - RANGE; x <= at.getX() + RANGE; x++) {
            for (int z = at.getZ() - RANGE; z <= at.getZ() + RANGE; z++) {
                BlockPos pos = new BlockPos(x, y, z);
                if (mod.getWorld().isAir(pos) && BuildGuard.mayBreak(mod, pos)) holes.add(pos);
            }
        }
        holes.sort((a, b) -> Double.compare(a.getSquaredDistance(at), b.getSquaredDistance(at)));
    }

    @Override
    protected Task onTick() {
        AltoClef mod = AltoClef.getInstance();
        if (done) return null;
        if (pending != null && mod.getWorld().getBlockState(pending).isOf(block)) {
            holes.remove(pending);
            filled++;
            pending = null;
            return null;
        }
        while (!holes.isEmpty()) {
            BlockPos pos = holes.get(0);
            if (mod.getWorld().getBlockState(pos).isOf(block)) {
                holes.remove(0);
                filled++;
                continue;
            }
            if (!mod.getWorld().isAir(pos) || !BuildGuard.mayBreak(mod, pos)) {
                holes.remove(0);
                continue;
            }
            if (mod.getItemStorage().getItemCount(item) < 1) {
                done = true;
                return null;
            }
            pending = pos;
            setDebugState("Fuellen " + pos.toShortString());
            return new PlaceBlockTask(pos, block);
        }
        done = true;
        return null;
    }

    @Override
    protected void onStop(Task interruptTask) {
    }

    @Override
    public boolean isFinished() {
        return done;
    }

    @Override
    protected boolean isEqual(Task other) {
        return other instanceof FillHolesTask task && task.block == block;
    }

    @Override
    protected String toDebugString() {
        return "Fill holes with " + block;
    }
}
