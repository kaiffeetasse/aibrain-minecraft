package adris.altoclef.commands;

import adris.altoclef.AltoClef;
import adris.altoclef.commandsystem.ArgParser;
import adris.altoclef.commandsystem.Command;
import adris.altoclef.commandsystem.exception.CommandException;
import gg.kai.body.DiscoveryLog;
import gg.kai.body.ExploreAreaTask;

/** B2.5: Gegend erkunden. */
public class ExploreCommand extends Command {
    public ExploreCommand() throws CommandException {
        super("explore", "Explores the area around the player");
    }

    @Override
    protected void call(AltoClef mod, ArgParser parser) throws CommandException {
        ExploreAreaTask task = new ExploreAreaTask();
        mod.runUserTask(task, () -> {
            if (task.isFinished()) DiscoveryLog.recordExplored(task.exploredPos(), task.distance());
            finish();
        });
    }
}
