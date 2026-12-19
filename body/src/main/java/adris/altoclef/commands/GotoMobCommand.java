package adris.altoclef.commands;

import adris.altoclef.AltoClef;
import adris.altoclef.commandsystem.ArgParser;
import adris.altoclef.commandsystem.Command;
import adris.altoclef.commandsystem.args.StringArg;
import adris.altoclef.commandsystem.exception.CommandException;
import adris.altoclef.commandsystem.exception.RuntimeCommandException;
import gg.kai.body.GoToMobTask;
import gg.kai.body.TargetLog;
import gg.kai.body.decide.Mobs;
import java.util.Locale;
import net.minecraft.entity.EntityType;
import net.minecraft.registry.Registries;
import net.minecraft.util.Identifier;

/** B2.3: zum naechsten Tier einer Art gehen. */
public class GotoMobCommand extends Command {
    public GotoMobCommand() throws CommandException {
        super("gotomob", "Walks to the nearest animal of a kind", new StringArg("mob"));
    }

    @Override
    protected void call(AltoClef mod, ArgParser parser) throws CommandException {
        String mob = parser.get(String.class).toLowerCase(Locale.ROOT);
        if (!Mobs.allowed(mob)) throw new RuntimeCommandException("Kenne ich nicht: " + mob);
        EntityType<?> type = Registries.ENTITY_TYPE.get(Identifier.ofVanilla(mob));
        if (type == null || type == EntityType.PLAYER) throw new RuntimeCommandException("Kenne ich nicht: " + mob);
        String canonical = Registries.ENTITY_TYPE.getId(type).getPath();
        GoToMobTask task = new GoToMobTask(type, canonical);
        mod.runUserTask(task, () -> {
            if (task.arrived() && task.target() != null) {
                TargetLog.record(canonical, task.target().getBlockPos());
            }
            finish();
        });
    }
}
