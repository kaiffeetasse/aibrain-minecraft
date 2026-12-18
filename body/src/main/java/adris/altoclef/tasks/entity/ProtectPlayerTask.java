package adris.altoclef.tasks.entity;

import adris.altoclef.AltoClef;
import adris.altoclef.tasks.movement.FollowPlayerTask;
import adris.altoclef.tasksystem.Task;
import gg.kai.body.decide.Bodyguard;
import net.minecraft.entity.Entity;
import net.minecraft.entity.mob.Angerable;
import net.minecraft.entity.mob.MobEntity;
import net.minecraft.entity.mob.Monster;
import net.minecraft.entity.player.PlayerEntity;

import java.util.ArrayList;
import java.util.List;
import java.util.Optional;

/** B3: bleibt beim Spieler und greift an, was ihn angreift. Hoert nicht von selbst auf. */
public class ProtectPlayerTask extends Task {
    private final String name;
    private final FollowPlayerTask follow;

    public ProtectPlayerTask(String name) {
        this.name = name;
        this.follow = new FollowPlayerTask(name);
    }

    @Override
    protected void onStart() {
    }

    @Override
    protected Task onTick() {
        AltoClef mod = AltoClef.getInstance();
        Optional<PlayerEntity> player = mod.getEntityTracker().getPlayerEntity(name);
        Optional<Entity> foe = player.flatMap(p -> attacker(mod, p));
        if (foe.isPresent()) {
            setDebugState("Greift an, was " + name + " angreift");
            return new KillEntityTask(foe.get(), false);
        }
        setDebugState("Bleibt bei " + name);
        return follow;
    }

    private static Optional<Entity> attacker(AltoClef mod, PlayerEntity player) {
        List<Bodyguard.Mob> mobs = new ArrayList<>();
        for (Entity entity : mod.getWorld().getEntities()) {
            if (!(entity instanceof MobEntity mob) || !mob.isAlive()) continue;
            boolean hostile = entity instanceof Monster && !(entity instanceof Angerable && !mob.isAttacking());
            mobs.add(new Bodyguard.Mob(entity.getId(), hostile, mob.isAttacking(), entity.distanceTo(player),
                    entity.distanceTo(mod.getPlayer())));
        }
        int id = Bodyguard.target(mobs, player.hurtTime > 0);
        return id < 0 ? Optional.empty() : Optional.ofNullable(mod.getWorld().getEntityById(id));
    }

    @Override
    protected void onStop(Task interruptTask) {
    }

    @Override
    public boolean isFinished() {
        return false;
    }

    @Override
    protected boolean isEqual(Task other) {
        return other instanceof ProtectPlayerTask task && task.name.equals(name);
    }

    @Override
    protected String toDebugString() {
        return "Beschuetzt " + name;
    }
}
