package adris.altoclef.commands;

import adris.altoclef.AltoClef;
import adris.altoclef.commandsystem.ArgParser;
import adris.altoclef.commandsystem.Command;
import adris.altoclef.commandsystem.exception.CommandException;
import gg.kai.body.UseBlockTask;
import gg.kai.body.UseLog;

/** B19.5: naechste Tuer oeffnen. */
public class UseDoorCommand extends Command {
    public UseDoorCommand() throws CommandException {
        super("usedoor", "Opens the nearest door");
    }

    @Override
    protected void call(AltoClef mod, ArgParser parser) throws CommandException {
        UseBlockTask task = new UseBlockTask(UseBlockTask.Kind.DOOR);
        mod.runUserTask(task, () -> {
            if (task.isFinished() && task.target() != null) UseLog.record("door", task.target());
            finish();
        });
    }
}
