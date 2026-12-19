package adris.altoclef.commands;

import adris.altoclef.AltoClef;
import adris.altoclef.commandsystem.ArgParser;
import adris.altoclef.commandsystem.Command;
import adris.altoclef.commandsystem.exception.CommandException;
import gg.kai.body.DiscoveryLog;
import gg.kai.body.FindVillageTask;

/** B2.5: Dorf in der Naehe finden. */
public class FindVillageCommand extends Command {
    public FindVillageCommand() throws CommandException {
        super("findvillage", "Finds the nearest village");
    }

    @Override
    protected void call(AltoClef mod, ArgParser parser) throws CommandException {
        FindVillageTask task = new FindVillageTask();
        mod.runUserTask(task, () -> {
            if (task.arrived() && task.villagePos() != null) DiscoveryLog.recordVillage(task.villagePos());
            finish();
        });
    }
}
