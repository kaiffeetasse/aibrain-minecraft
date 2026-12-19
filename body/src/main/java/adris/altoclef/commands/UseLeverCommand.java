package adris.altoclef.commands;

import adris.altoclef.AltoClef;
import adris.altoclef.commandsystem.ArgParser;
import adris.altoclef.commandsystem.Command;
import adris.altoclef.commandsystem.exception.CommandException;
import gg.kai.body.UseBlockTask;
import gg.kai.body.UseLog;

/** B19.5: naechsten Hebel umlegen. */
public class UseLeverCommand extends Command {
    public UseLeverCommand() throws CommandException {
        super("uselever", "Pulls the nearest lever");
    }

    @Override
    protected void call(AltoClef mod, ArgParser parser) throws CommandException {
        UseBlockTask task = new UseBlockTask(UseBlockTask.Kind.LEVER);
        mod.runUserTask(task, () -> {
            if (task.isFinished() && task.target() != null) UseLog.record("lever", task.target());
            finish();
        });
    }
}
