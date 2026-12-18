package adris.altoclef.commands;

import adris.altoclef.AltoClef;
import adris.altoclef.commandsystem.ArgParser;
import adris.altoclef.commandsystem.Command;
import adris.altoclef.commandsystem.args.IntArg;
import adris.altoclef.commandsystem.exception.CommandException;
import gg.kai.body.ShootTargetTask;
import net.minecraft.util.math.BlockPos;

/** M1: mit dem Bogen auf den Zielblock bei x y z schiessen. */
public class ShootCommand extends Command {
    public ShootCommand() throws CommandException {
        super("shoot", "Shoots a target block at x y z",
                new IntArg("x"), new IntArg("y"), new IntArg("z"));
    }

    @Override
    protected void call(AltoClef mod, ArgParser parser) throws CommandException {
        int x = parser.get(Integer.class), y = parser.get(Integer.class), z = parser.get(Integer.class);
        mod.runUserTask(new ShootTargetTask(new BlockPos(x, y, z)), this::finish);
    }
}
