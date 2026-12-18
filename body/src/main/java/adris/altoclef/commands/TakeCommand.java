package adris.altoclef.commands;

import adris.altoclef.AltoClef;
import adris.altoclef.TaskCatalogue;
import adris.altoclef.commandsystem.ArgParser;
import adris.altoclef.commandsystem.Command;
import adris.altoclef.commandsystem.args.IntArg;
import adris.altoclef.commandsystem.args.StringArg;
import adris.altoclef.commandsystem.exception.CommandException;
import adris.altoclef.commandsystem.exception.RuntimeCommandException;
import adris.altoclef.tasks.container.PickupFromContainerTask;
import adris.altoclef.util.ItemTarget;
import gg.kai.body.ChestGuard;
import net.minecraft.util.math.BlockPos;

/** B20: aus einer Truhe nehmen, bis so viele im Inventar sind. Fremde Truhen bleiben zu. */
public class TakeCommand extends Command {
    public TakeCommand() throws CommandException {
        super("take", "Takes items from the chest at x y z, only if it is ours or released",
                new IntArg("x"), new IntArg("y"), new IntArg("z"), new StringArg("item"), new IntArg("count"));
    }

    @Override
    protected void call(AltoClef mod, ArgParser parser) throws CommandException {
        int x = parser.get(Integer.class), y = parser.get(Integer.class), z = parser.get(Integer.class);
        String item = parser.get(String.class);
        int count = parser.get(Integer.class);
        BlockPos pos = new BlockPos(x, y, z);
        if (!TaskCatalogue.taskExists(item)) throw new RuntimeCommandException("Kenne ich nicht: " + item);
        if (!ChestGuard.isChest(mod.getWorld(), pos)) throw new RuntimeCommandException("Bei " + x + " " + y + " " + z + " steht keine Truhe");
        if (!ChestGuard.mayOpen(mod, pos, false)) {
            throw new RuntimeCommandException("Die Truhe bei " + x + " " + y + " " + z + " gehört nicht mir");
        }
        mod.runUserTask(new PickupFromContainerTask(pos, new ItemTarget(item, count)).exactly(), this::finish);
    }
}
