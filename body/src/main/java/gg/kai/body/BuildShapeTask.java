package gg.kai.body;

import adris.altoclef.AltoClef;
import adris.altoclef.tasks.construction.PlaceBlockTask;
import adris.altoclef.tasksystem.Task;
import adris.altoclef.util.ItemTarget;
import java.util.ArrayList;
import java.util.List;
import net.minecraft.block.Block;
import net.minecraft.block.Blocks;
import net.minecraft.item.Item;
import net.minecraft.util.math.BlockPos;

/** B12.3: eine Liste von Bloecken hinsetzen, mit PlaceBlockTask. */
public class BuildShapeTask extends Task {
    private final List<BlockPos> todo;
    private final List<BlockPos> placed = new ArrayList<>();
    private final Block block;
    private final Item item;
    private boolean done;
    private BlockPos pending;

    public BuildShapeTask(List<BlockPos> positions, Block block, Item item) {
        this.todo = new ArrayList<>(positions);
        this.block = block;
        this.item = item;
    }

    public List<BlockPos> placed() {
        return placed;
    }

    @Override
    protected void onStart() {
        done = false;
        pending = null;
    }

    @Override
    protected Task onTick() {
        AltoClef mod = AltoClef.getInstance();
        if (done) return null;
        if (pending != null && mod.getWorld().getBlockState(pending).isOf(block)) {
            placed.add(pending);
            todo.remove(pending);
            pending = null;
            return null;
        }
        while (!todo.isEmpty()) {
            BlockPos pos = todo.get(0);
            if (mod.getWorld().getBlockState(pos).isOf(block)) {
                placed.add(pos);
                todo.remove(0);
                continue;
            }
            if (!mod.getWorld().getBlockState(pos).isAir()
                    && !mod.getWorld().getBlockState(pos).isOf(Blocks.WATER)) {
                if (!BuildGuard.mayBreak(mod, pos)) {
                    todo.remove(0);
                    continue;
                }
            }
            if (mod.getItemStorage().getItemCount(item) < 1) {
                done = true;
                return null;
            }
            pending = pos;
            setDebugState("Baue " + pos.toShortString());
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
        return other instanceof BuildShapeTask task && task.block == block;
    }

    @Override
    protected String toDebugString() {
        return "Build with " + block;
    }
}
