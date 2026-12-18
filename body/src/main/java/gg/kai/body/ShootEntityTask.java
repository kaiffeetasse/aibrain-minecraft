package gg.kai.body;

import adris.altoclef.AltoClef;
import adris.altoclef.tasksystem.Task;
import adris.altoclef.util.helpers.LookHelper;
import baritone.api.utils.Rotation;
import baritone.api.utils.input.Input;
import gg.kai.body.decide.Bow;
import net.minecraft.entity.Entity;
import net.minecraft.item.Items;
import net.minecraft.util.math.Vec3d;

/** M1.3: laufende Ziele mit Vorhalt treffen, also dorthin schiessen, wo sie beim Einschlag sind. */
public class ShootEntityTask extends Task {
    private static final int AIM_TICKS = 2;
    private static final int FINISH_TICKS = 5;
    private static final double AIR_DRAG = 0.98;

    private final Entity target;
    private boolean drawing;
    private boolean shot;
    private boolean failed;
    private int aimTicks;
    private int finishTicks;

    public ShootEntityTask(Entity target) {
        this.target = target;
    }

    @Override
    protected void onStart() {
        drawing = false;
        shot = false;
        failed = false;
        aimTicks = 0;
        finishTicks = 0;
    }

    private Rotation aim(AltoClef mod) {
        var player = mod.getPlayer();
        Vec3d eye = player.getEyePos();
        Vec3d center = target.getBoundingBox().getCenter();
        Vec3d velocity = target.getVelocity();
        Vec3d point = center;
        double angle = Double.NaN;
        for (int pass = 0; pass < 3; pass++) {
            double dx = point.x - eye.x, dz = point.z - eye.z;
            double distance = Math.sqrt(dx * dx + dz * dz);
            angle = Bow.pitch(distance, point.y - eye.y);
            if (Double.isNaN(angle)) return null;
            int ticks = Bow.ticks(angle, distance);
            double factor = (1 - Math.pow(AIR_DRAG, ticks)) / (1 - AIR_DRAG);
            point = center.add(velocity.multiply(factor));
        }
        double dx = point.x - eye.x, dz = point.z - eye.z;
        float yaw = (float) (Math.toDegrees(Math.atan2(dz, dx)) - 90);
        return new Rotation(yaw, (float) -angle);
    }

    @Override
    protected Task onTick() {
        AltoClef mod = AltoClef.getInstance();
        if (mod.getPlayer() == null) return null;
        if (shot) {
            finishTicks++;
            return null;
        }
        if (!target.isAlive()) {
            failed = true;
            return null;
        }
        if (!mod.getItemStorage().hasItem(Items.BOW) || !mod.getItemStorage().hasItem(Items.ARROW)) {
            mod.logWarning("Kein Bogen oder keine Pfeile");
            failed = true;
            return null;
        }
        Rotation look = aim(mod);
        if (look == null) {
            mod.logWarning("Ziel ist ausser Reichweite");
            failed = true;
            return null;
        }
        LookHelper.lookAt(look);
        if (!mod.getSlotHandler().forceEquipItem(Items.BOW)) return null;
        if (aimTicks < AIM_TICKS) {
            aimTicks++;
            setDebugState("ziele mit Vorhalt");
            return null;
        }
        if (!drawing) {
            mod.getInputControls().hold(Input.CLICK_RIGHT);
            drawing = true;
            setDebugState("spanne");
            return null;
        }
        if (mod.getPlayer().getItemUseTime() > 20 && mod.getPlayer().getActiveItem().getItem() == Items.BOW) {
            mod.getInputControls().release(Input.CLICK_RIGHT);
            drawing = false;
            shot = true;
            setDebugState("Pfeil abgeschossen");
        }
        return null;
    }

    @Override
    protected void onStop(Task interruptTask) {
        if (drawing) AltoClef.getInstance().getInputControls().release(Input.CLICK_RIGHT);
    }

    @Override
    public boolean isFinished() {
        return failed || (shot && finishTicks >= FINISH_TICKS);
    }

    @Override
    protected boolean isEqual(Task other) {
        return other instanceof ShootEntityTask task && task.target == target;
    }

    @Override
    protected String toDebugString() {
        return "ShootEntity " + target.getType().getUntranslatedName();
    }
}
