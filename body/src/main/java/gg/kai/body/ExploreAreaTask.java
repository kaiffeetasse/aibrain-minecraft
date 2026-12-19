package gg.kai.body;

import adris.altoclef.AltoClef;
import adris.altoclef.tasks.movement.TimeoutWanderTask;
import adris.altoclef.tasksystem.Task;
import net.minecraft.util.math.BlockPos;
import net.minecraft.util.math.Vec3d;

/** B2.5: erkundet die Gegend, bis er sich wirklich bewegt hat. */
public class ExploreAreaTask extends Task {
    private static final double FAR = 20.0;
    private static final int LIMIT = 600;
    private Vec3d start;
    private Vec3d best;
    private double bestDistance;
    private int ticks;
    private boolean done;
    private Task wander;

    public BlockPos exploredPos() {
        return best == null ? null : new BlockPos((int) Math.floor(best.x), (int) Math.floor(best.y),
                (int) Math.floor(best.z)).toImmutable();
    }

    public double distance() {
        return bestDistance;
    }

    @Override
    protected void onStart() {
        start = AltoClef.getInstance().getPlayer().getPos();
        best = start;
        bestDistance = 0;
        ticks = 0;
        done = false;
        wander = null;
    }

    @Override
    protected Task onTick() {
        AltoClef mod = AltoClef.getInstance();
        if (done) return null;
        Vec3d pos = mod.getPlayer().getPos();
        double d = Math.hypot(pos.x - start.x, pos.z - start.z);
        if (d > bestDistance) {
            bestDistance = d;
            best = pos;
        }
        if (bestDistance >= FAR || ++ticks > LIMIT) {
            done = true;
            return null;
        }
        setDebugState("Erkunde Gegend");
        if (wander == null) wander = new TimeoutWanderTask(true);
        return wander;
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
        return other instanceof ExploreAreaTask;
    }

    @Override
    protected String toDebugString() {
        return "Explore the area";
    }
}
