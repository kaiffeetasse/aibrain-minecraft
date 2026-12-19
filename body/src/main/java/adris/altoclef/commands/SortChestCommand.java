package adris.altoclef.commands;

import adris.altoclef.AltoClef;
import adris.altoclef.commandsystem.ArgParser;
import adris.altoclef.commandsystem.Command;
import adris.altoclef.commandsystem.args.IntArg;
import adris.altoclef.commandsystem.exception.CommandException;
import adris.altoclef.commandsystem.exception.RuntimeCommandException;
import adris.altoclef.tasks.container.SortInChestTask;
import gg.kai.body.ChestGuard;
import gg.kai.body.ChestLog;
import net.minecraft.util.math.BlockPos;

/** B8.3: gleiche Stapel in einer Truhe zusammenlegen. */
public class SortChestCommand extends Command {
    public SortChestCommand() throws CommandException {
        super("sortchest", "Sorts the chest at x y z into stacked slots",
                new IntArg("x"), new IntArg("y"), new IntArg("z"));
    }

    @Override
    protected void call(AltoClef mod, ArgParser parser) throws CommandException {
        BlockPos pos = new BlockPos(parser.get(Integer.class), parser.get(Integer.class), parser.get(Integer.class));
        if (!ChestGuard.isChest(mod.getWorld(), pos)) throw new RuntimeCommandException("Dort steht keine Truhe");
        SortInChestTask task = new SortInChestTask(pos);
        mod.runUserTask(task, () -> {
            if (task.isFinished()) ChestLog.record("sort", pos, task.items());
            finish();
        });
    }
}
