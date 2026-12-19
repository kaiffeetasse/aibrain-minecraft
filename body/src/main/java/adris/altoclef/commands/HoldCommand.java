package adris.altoclef.commands;

import adris.altoclef.AltoClef;
import adris.altoclef.TaskCatalogue;
import adris.altoclef.commandsystem.ArgParser;
import adris.altoclef.commandsystem.Command;
import adris.altoclef.commandsystem.args.StringArg;
import adris.altoclef.commandsystem.exception.CommandException;
import adris.altoclef.commandsystem.exception.RuntimeCommandException;
import adris.altoclef.tasks.misc.HoldItemTask;
import adris.altoclef.util.ItemTarget;

/** U12.5: einen Gegenstand in die Haupthand nehmen. */
public class HoldCommand extends Command {
    public HoldCommand() throws CommandException {
        super("hold", "Holds an item from the inventory in the main hand", new StringArg("item"));
    }

    @Override
    protected void call(AltoClef mod, ArgParser parser) throws CommandException {
        String item = parser.get(String.class);
        if (!TaskCatalogue.taskExists(item)) throw new RuntimeCommandException("Kenne ich nicht: " + item);
        ItemTarget target = new ItemTarget(item, 1);
        if (mod.getItemStorage().getItemCount(target) < 1) {
            throw new RuntimeCommandException("Habe keinen " + item + " dabei.");
        }
        mod.runUserTask(new HoldItemTask(target), this::finish);
    }
}
