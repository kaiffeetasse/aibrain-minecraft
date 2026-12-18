package adris.altoclef.commands;

import adris.altoclef.AltoClef;
import adris.altoclef.commandsystem.ArgParser;
import adris.altoclef.commandsystem.Command;
import adris.altoclef.commandsystem.exception.CommandException;
import gg.kai.body.ShootEntityTask;
import java.util.Optional;
import net.minecraft.entity.Entity;
import net.minecraft.entity.mob.SkeletonEntity;

/** M1.3: das naechste Skelett mit Vorhalt abschiessen. */
public class ShootMobCommand extends Command {
    public ShootMobCommand() throws CommandException {
        super("shootmob", "Shoots the closest skeleton with lead");
    }

    @Override
    protected void call(AltoClef mod, ArgParser parser) throws CommandException {
        Optional<Entity> target = mod.getEntityTracker().getClosestEntity(SkeletonEntity.class);
        if (target.isEmpty()) {
            mod.logWarning("Kein Skelett in Sicht");
            finish();
            return;
        }
        mod.runUserTask(new ShootEntityTask(target.get()), this::finish);
    }
}
