package gg.kai.body;

import adris.altoclef.AltoClef;
import adris.altoclef.tasks.InteractWithBlockTask;
import adris.altoclef.tasksystem.Task;
import net.minecraft.block.BlockState;
import net.minecraft.block.Blocks;
import net.minecraft.block.DoorBlock;
import net.minecraft.block.LeverBlock;
import net.minecraft.block.enums.DoubleBlockHalf;
import net.minecraft.util.math.BlockPos;
import net.minecraft.util.math.Vec3d;

/** B19.5: oeffnet die naechste Tuer oder legt den naechsten Hebel um. */
public class UseBlockTask extends Task {
    public enum Kind { DOOR, LEVER }

    private final Kind kind;
    private BlockPos target;
    private Task interact;
    private boolean done;

    public UseBlockTask(Kind kind) {
        this.kind = kind;
    }

    public BlockPos target() {
        return target;
    }

    private boolean isTarget(AltoClef mod, BlockPos pos) {
        BlockState state = mod.getWorld().getBlockState(pos);
        if (kind == Kind.DOOR) {
            return state.getBlock() instanceof DoorBlock && state.get(DoorBlock.HALF) == DoubleBlockHalf.LOWER;
        }
        return state.isOf(Blocks.LEVER);
    }

    private boolean desired(AltoClef mod, BlockPos pos) {
        BlockState state = mod.getWorld().getBlockState(pos);
        if (kind == Kind.DOOR) {
            return state.getBlock() instanceof DoorBlock && state.get(DoorBlock.OPEN);
        }
        return state.isOf(Blocks.LEVER) && state.get(LeverBlock.POWERED);
    }

    private BlockPos find(AltoClef mod) {
        Vec3d from = mod.getPlayer().getPos();
        BlockPos center = mod.getPlayer().getBlockPos();
        BlockPos best = null;
        double bestDist = Double.POSITIVE_INFINITY;
        for (int dx = -10; dx <= 10; dx++) {
            for (int dy = -4; dy <= 4; dy++) {
                for (int dz = -10; dz <= 10; dz++) {
                    BlockPos pos = center.add(dx, dy, dz);
                    if (!isTarget(mod, pos)) continue;
                    double d = pos.toCenterPos().squaredDistanceTo(from);
                    if (d < bestDist) {
                        bestDist = d;
                        best = pos.toImmutable();
                    }
                }
            }
        }
        return best;
    }

    @Override
    protected void onStart() {
        target = null;
        interact = null;
        done = false;
    }

    @Override
    protected Task onTick() {
        AltoClef mod = AltoClef.getInstance();
        if (done) return null;
        if (target != null && (!isTarget(mod, target) || desired(mod, target))) {
            done = true;
            return null;
        }
        if (target == null) {
            target = find(mod);
            if (target == null) {
                setDebugState(kind == Kind.DOOR ? "Suche Tuer" : "Suche Hebel");
                return null;
            }
            interact = new InteractWithBlockTask(target);
        }
        if (desired(mod, target)) {
            done = true;
            return null;
        }
        setDebugState((kind == Kind.DOOR ? "Oeffne Tuer " : "Lege Hebel um ") + target.toShortString());
        return interact;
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
        return other instanceof UseBlockTask task && task.kind == kind;
    }

    @Override
    protected String toDebugString() {
        return kind == Kind.DOOR ? "Open a door" : "Pull a lever";
    }
}
