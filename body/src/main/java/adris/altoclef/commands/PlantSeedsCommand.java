package adris.altoclef.commands;

import adris.altoclef.AltoClef;
import adris.altoclef.TaskCatalogue;
import adris.altoclef.commandsystem.ArgParser;
import adris.altoclef.commandsystem.Command;
import adris.altoclef.commandsystem.args.StringArg;
import adris.altoclef.commandsystem.exception.CommandException;
import adris.altoclef.commandsystem.exception.RuntimeCommandException;
import adris.altoclef.util.ItemTarget;
import gg.kai.body.PflanzLog;
import gg.kai.body.PlantSeedsTask;
import net.minecraft.item.Item;
import net.minecraft.registry.Registries;

/** B6.3: Samen auf leeres Farmland setzen. */
public class PlantSeedsCommand extends Command {
    public PlantSeedsCommand() throws CommandException {
        super("plantseeds", "Plants seeds from the inventory on empty farmland nearby",
                new StringArg("seeds", "wheat_seeds"));
    }

    @Override
    protected void call(AltoClef mod, ArgParser parser) throws CommandException {
        String seeds = parser.get(String.class);
        if (!TaskCatalogue.taskExists(seeds)) throw new RuntimeCommandException("Kenne ich nicht: " + seeds);
        ItemTarget target = new ItemTarget(seeds, 1);
        if (mod.getItemStorage().getItemCount(target) < 1) {
            throw new RuntimeCommandException("Habe keine " + seeds + " dabei.");
        }
        Item seed = target.getMatches()[0];
        PlantSeedsTask task = new PlantSeedsTask(seed);
        mod.runUserTask(task, () -> {
            if (task.planted() > 0) PflanzLog.record(Registries.ITEM.getId(seed).getPath(), task.planted());
            finish();
        });
    }
}
