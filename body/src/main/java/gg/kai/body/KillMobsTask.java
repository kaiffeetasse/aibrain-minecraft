package gg.kai.body;

import adris.altoclef.AltoClef;
import adris.altoclef.tasks.entity.KillEntityTask;
import adris.altoclef.tasks.movement.TimeoutWanderTask;
import adris.altoclef.tasksystem.Task;
import gg.kai.body.decide.Mobs;
import java.util.HashSet;
import java.util.Set;
import net.minecraft.entity.Entity;
import net.minecraft.entity.EntityType;
import net.minecraft.entity.passive.TameableEntity;
import net.minecraft.entity.player.PlayerEntity;
import net.minecraft.util.math.Vec3d;

/** U3.3: tötet genau so viele der gewuenschten Tiere und meidet Spieler, gezähmte und benannte. */
public class KillMobsTask extends Task {
    private final EntityType<?> type;
    private final String name;
    private final int target;
    private final Set<Integer> counted = new HashSet<>();
    private Entity current;
    private int killed;
    private TimeoutWanderTask wander;

    public KillMobsTask(EntityType<?> type, String name, int target) {
        this.type = type;
        this.name = name;
        this.target = target;
    }

    public int killed() {
        return killed;
    }

    private boolean valid(Entity entity) {
        boolean tamed = entity instanceof TameableEntity animal && animal.isTamed();
        return Mobs.mayAttack(entity instanceof PlayerEntity, tamed, entity.hasCustomName(),
                entity.isAlive() && entity.getType() == type);
    }

    @Override
    protected void onStart() {
        killed = 0;
        counted.clear();
        current = null;
        wander = null;
    }

    @Override
    protected Task onTick() {
        AltoClef mod = AltoClef.getInstance();
        if (killed >= target) return null;
        if (current != null && !valid(current)) {
            if (!current.isAlive() && counted.add(current.getId())) killed++;
            current = null;
        }
        if (current == null) {
            Vec3d pos = mod.getPlayer().getPos();
            Entity best = null;
            double distance = Double.POSITIVE_INFINITY;
            for (Entity entity : mod.getWorld().getEntities()) {
                if (!valid(entity)) continue;
                double d = entity.squaredDistanceTo(pos);
                if (d < distance) {
                    distance = d;
                    best = entity;
                }
            }
            if (best == null) {
                setDebugState("Suche " + name + " (" + killed + "/" + target + ")");
                if (wander == null || wander.isFinished()) wander = new TimeoutWanderTask();
                return wander;
            }
            current = best;
            wander = null;
        }
        setDebugState("Toete " + name + " (" + killed + "/" + target + ")");
        return new KillEntityTask(current, false);
    }

    @Override
    protected void onStop(Task interruptTask) {
    }

    @Override
    public boolean isFinished() {
        return killed >= target;
    }

    @Override
    protected boolean isEqual(Task other) {
        return other instanceof KillMobsTask task && task.type.equals(type) && task.target == target;
    }

    @Override
    protected String toDebugString() {
        return "Kill " + target + " " + name;
    }
}
