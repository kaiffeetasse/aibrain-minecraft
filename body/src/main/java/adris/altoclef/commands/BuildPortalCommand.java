package adris.altoclef.commands;

import adris.altoclef.AltoClef;
import adris.altoclef.commandsystem.ArgParser;
import adris.altoclef.commandsystem.Command;
import adris.altoclef.commandsystem.args.IntArg;
import adris.altoclef.commandsystem.exception.CommandException;
import adris.altoclef.commandsystem.exception.RuntimeCommandException;
import gg.kai.body.PortalBuildTask;
import gg.kai.body.PortalLog;
import net.minecraft.util.math.BlockPos;

/** B10.3: Netherportal bauen und anzünden: buildportal <x> <y> <z>. */
public class BuildPortalCommand extends Command {
    public BuildPortalCommand() throws CommandException {
        super("buildportal", "Builds and lights a nether portal at the inner bottom corner",
                new IntArg("x"), new IntArg("y"), new IntArg("z"));
    }

    @Override
    protected void call(AltoClef mod, ArgParser parser) throws CommandException {
        BlockPos origin = new BlockPos(parser.get(Integer.class), parser.get(Integer.class), parser.get(Integer.class));
        if (mod.getItemStorage().getItemCount(net.minecraft.item.Items.OBSIDIAN) < 10) {
            throw new RuntimeCommandException("Ich brauche mindestens 10 Obsidian.");
        }
        PortalBuildTask task = new PortalBuildTask(origin);
        mod.runUserTask(task, () -> {
            if (task.isFinished() && task.portalPos() != null) PortalLog.record(task.portalPos());
            finish();
        });
    }
}
