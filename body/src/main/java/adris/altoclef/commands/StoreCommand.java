package adris.altoclef.commands;

import adris.altoclef.AltoClef;
import adris.altoclef.TaskCatalogue;
import adris.altoclef.commandsystem.ArgParser;
import adris.altoclef.commandsystem.Command;
import adris.altoclef.commandsystem.args.IntArg;
import adris.altoclef.commandsystem.args.StringArg;
import adris.altoclef.commandsystem.exception.CommandException;
import adris.altoclef.commandsystem.exception.RuntimeCommandException;
import adris.altoclef.util.ItemTarget;
import gg.kai.body.StoreNearbyTask;

/** B20.3: so viele Stueck in eine eigene oder freigegebene Truhe in der Naehe legen, sonst eine neue bauen. */
public class StoreCommand extends Command {
    public StoreCommand() throws CommandException {
        super("store", "Puts items into a nearby chest that is ours or released, or places a new one",
                new StringArg("item"), new IntArg("count"));
    }

    @Override
    protected void call(AltoClef mod, ArgParser parser) throws CommandException {
        String item = parser.get(String.class);
        int count = parser.get(Integer.class);
        if (!TaskCatalogue.taskExists(item)) throw new RuntimeCommandException("Kenne ich nicht: " + item);
        ItemTarget target = new ItemTarget(item, count);
        if (mod.getItemStorage().getItemCount(target) < count) {
            throw new RuntimeCommandException("Habe nicht genug dabei: " + item);
        }
        StoreNearbyTask task = new StoreNearbyTask(target);
        mod.runUserTask(task, () -> {
            task.remember();
            finish();
        });
    }
}
