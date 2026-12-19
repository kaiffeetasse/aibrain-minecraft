package gg.kai.body;

import adris.altoclef.AltoClef;
import adris.altoclef.tasks.movement.GetToEntityTask;
import adris.altoclef.tasks.movement.TimeoutWanderTask;
import adris.altoclef.tasksystem.Task;
import net.minecraft.entity.Entity;
import net.minecraft.entity.EntityType;
import net.minecraft.util.math.Vec3d;

/** B2.3: geht zum naechsten Tier dieser Art. */
public class GoToMobTask extends Task {
    private static final double ARRIVED = 3.0;
    private final EntityType<?> type;
    private final String name;
    private Entity target;
    private boolean arrived;
    private TimeoutWanderTask wander;

    public GoToMobTask(EntityType<?> type, String name) {
        this.type = type;
        this.name = name;
    }

    public boolean arrived() {
        return arrived;
    }

    public Entity target() {
        return target;
    }

    @Override
    protected void onStart() {
        arrived = false;
        target = null;
        wander = null;
    }

    @Override
    protected Task onTick() {
        AltoClef mod = AltoClef.getInstance();
        if (arrived) return null;
        if (target == null || !target.isAlive() || target.getType() != type) {
            Vec3d pos = mod.getPlayer().getPos();
            Entity best = null;
            double distance = Double.POSITIVE_INFINITY;
            for (Entity entity : mod.getWorld().getEntities()) {
                if (!entity.isAlive() || entity.getType() != type) continue;
                double d = entity.squaredDistanceTo(pos);
                if (d < distance) {
                    distance = d;
                    best = entity;
                }
            }
            target = best;
            if (target == null) {
                setDebugState("Suche " + name);
                if (wander == null || wander.isFinished()) wander = new TimeoutWanderTask();
                return wander;
            }
            wander = null;
        }
        if (target.squaredDistanceTo(mod.getPlayer()) <= ARRIVED * ARRIVED) {
            arrived = true;
            setDebugState("Bei " + name + " angekommen");
            return null;
        }
        setDebugState("Gehe zu " + name);
        return new GetToEntityTask(target, ARRIVED, false);
    }

    @Override
    protected void onStop(Task interruptTask) {
    }

    @Override
    public boolean isFinished() {
        return arrived;
    }

    @Override
    protected boolean isEqual(Task other) {
        return other instanceof GoToMobTask task && task.type == type;
    }

    @Override
    protected String toDebugString() {
        return "Go to " + name;
    }
}
