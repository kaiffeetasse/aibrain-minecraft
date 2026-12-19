package gg.kai.body;

import adris.altoclef.AltoClef;
import adris.altoclef.tasks.resources.CollectCropTask;
import adris.altoclef.tasksystem.Task;
import adris.altoclef.util.ItemTarget;
import java.util.ArrayList;
import java.util.List;
import net.minecraft.block.Block;
import net.minecraft.block.BlockState;
import net.minecraft.block.Blocks;
import net.minecraft.block.CropBlock;
import net.minecraft.item.Items;
import net.minecraft.util.math.BlockPos;

/** B6.3: reifen Weizen in der Naehe ernten, auf CollectCropTask aufgebaut. */
public class HarvestTask extends Task {
    private static final int RANGE = 12;
    private final List<BlockPos> crops = new ArrayList<>();
    private Task inner;
    private boolean done;

    public int harvested() {
        return crops.size();
    }

    @Override
    protected void onStart() {
        AltoClef mod = AltoClef.getInstance();
        crops.clear();
        inner = null;
        done = false;
        BlockPos at = mod.getPlayer().getBlockPos();
        for (BlockPos pos : BlockPos.iterate(at.add(-RANGE, -3, -RANGE), at.add(RANGE, 3, RANGE))) {
            BlockState state = mod.getWorld().getBlockState(pos);
            if (state.getBlock() == Blocks.WHEAT && state.getBlock() instanceof CropBlock crop && crop.isMature(state)) {
                crops.add(pos.toImmutable());
            }
        }
        crops.sort((a, b) -> Double.compare(a.getSquaredDistance(at), b.getSquaredDistance(at)));
    }

    @Override
    protected Task onTick() {
        if (done) return null;
        if (crops.isEmpty()) {
            done = true;
            return null;
        }
        if (inner == null) {
            inner = new CollectCropTask(new ItemTarget(Items.WHEAT, crops.size()), new Block[]{Blocks.WHEAT},
                    Items.WHEAT_SEEDS);
        }
        if (inner.isFinished()) {
            done = true;
            return null;
        }
        setDebugState("Ernte Weizen, noch " + crops.size());
        return inner;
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
        return other instanceof HarvestTask;
    }

    @Override
    protected String toDebugString() {
        return "Harvest wheat";
    }
}
