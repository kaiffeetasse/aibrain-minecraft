package gg.kai.body;

import adris.altoclef.AltoClef;
import adris.altoclef.tasks.InteractWithBlockTask;
import adris.altoclef.tasksystem.Task;
import adris.altoclef.util.ItemTarget;
import adris.altoclef.util.helpers.WorldHelper;
import java.util.ArrayList;
import java.util.List;
import net.minecraft.block.Blocks;
import net.minecraft.item.Item;
import net.minecraft.util.math.BlockPos;
import net.minecraft.util.math.Direction;

/** B6.3: Samen auf leeres Farmland in der Naehe setzen. */
public class PlantSeedsTask extends Task {
    private static final int RANGE = 12;
    private final Item seed;
    private final ItemTarget target;
    private final List<BlockPos> fields = new ArrayList<>();
    private int index;
    private int planted;
    private boolean done;
    private BlockPos last;

    public PlantSeedsTask(Item seed) {
        this.seed = seed;
        this.target = new ItemTarget(seed, 1);
    }

    public int planted() {
        return planted;
    }

    @Override
    protected void onStart() {
        AltoClef mod = AltoClef.getInstance();
        fields.clear();
        index = 0;
        planted = 0;
        done = false;
        last = null;
        BlockPos at = mod.getPlayer().getBlockPos();
        for (BlockPos pos : BlockPos.iterate(at.add(-RANGE, -3, -RANGE), at.add(RANGE, 3, RANGE))) {
            if (mod.getWorld().getBlockState(pos).isOf(Blocks.FARMLAND)
                    && WorldHelper.isAir(pos.up()) && BuildGuard.mayBreak(mod, pos.up())) {
                fields.add(pos.toImmutable());
            }
        }
        fields.sort((a, b) -> Double.compare(a.getSquaredDistance(at), b.getSquaredDistance(at)));
    }

    @Override
    protected Task onTick() {
        AltoClef mod = AltoClef.getInstance();
        if (done) return null;
        if (last != null && !WorldHelper.isAir(last.up())) {
            planted++;
            index++;
            last = null;
            return null;
        }
        if (index >= fields.size() || mod.getItemStorage().getItemCount(target) < 1) {
            done = true;
            return null;
        }
        BlockPos field = fields.get(index);
        if (!mod.getWorld().getBlockState(field).isOf(Blocks.FARMLAND) || !WorldHelper.isAir(field.up())) {
            index++;
            return null;
        }
        last = field;
        setDebugState("Sae " + seed + " auf " + field.up().toShortString());
        return new InteractWithBlockTask(target, Direction.UP, field, true);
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
        return other instanceof PlantSeedsTask task && task.seed == seed;
    }

    @Override
    protected String toDebugString() {
        return "Plant " + seed;
    }
}
