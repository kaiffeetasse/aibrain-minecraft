package adris.altoclef.commands;

import adris.altoclef.AltoClef;
import adris.altoclef.commandsystem.ArgParser;
import adris.altoclef.commandsystem.Command;
import adris.altoclef.commandsystem.exception.CommandException;
import gg.kai.body.ErnteLog;
import gg.kai.body.HarvestTask;

/** B6.3: reifen Weizen in der Naehe ernten. */
public class HarvestCommand extends Command {
    public HarvestCommand() throws CommandException {
        super("harvest", "Harvests ripe wheat nearby");
    }

    @Override
    protected void call(AltoClef mod, ArgParser parser) throws CommandException {
        HarvestTask task = new HarvestTask();
        mod.runUserTask(task, () -> {
            if (task.isFinished() && task.harvested() > 0) ErnteLog.record("wheat", task.harvested());
            finish();
        });
    }
}
