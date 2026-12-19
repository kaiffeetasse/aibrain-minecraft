package adris.altoclef.commands;

import adris.altoclef.AltoClef;
import adris.altoclef.commandsystem.ArgParser;
import adris.altoclef.commandsystem.Command;
import adris.altoclef.commandsystem.args.IntArg;
import adris.altoclef.commandsystem.exception.CommandException;
import adris.altoclef.commandsystem.exception.RuntimeCommandException;
import adris.altoclef.tasks.container.LookInChestTask;
import gg.kai.body.ChestGuard;
import gg.kai.body.ChestLog;
import net.minecraft.util.math.BlockPos;

/** B9.3: Inhalt einer Truhe ansehen. */
public class LookChestCommand extends Command {
    public LookChestCommand() throws CommandException {
        super("lookchest", "Reports the contents of the chest at x y z",
                new IntArg("x"), new IntArg("y"), new IntArg("z"));
    }

    @Override
    protected void call(AltoClef mod, ArgParser parser) throws CommandException {
        BlockPos pos = new BlockPos(parser.get(Integer.class), parser.get(Integer.class), parser.get(Integer.class));
        if (!ChestGuard.isChest(mod.getWorld(), pos)) throw new RuntimeCommandException("Dort steht keine Truhe");
        LookInChestTask task = new LookInChestTask(pos);
        mod.runUserTask(task, () -> {
            if (task.isFinished()) ChestLog.record("look", pos, task.items());
            finish();
        });
    }
}
