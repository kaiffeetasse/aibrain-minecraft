package adris.altoclef.commands;

import adris.altoclef.AltoClef;
import adris.altoclef.commandsystem.ArgParser;
import adris.altoclef.commandsystem.Command;
import adris.altoclef.commandsystem.exception.CommandException;
import adris.altoclef.tasks.misc.JumpTask;
import gg.kai.body.JumpLog;

/** B2.4: einmal springen. */
public class JumpCommand extends Command {
    public JumpCommand() throws CommandException {
        super("jump", "Jumps once");
    }

    @Override
    protected void call(AltoClef mod, ArgParser parser) throws CommandException {
        JumpTask task = new JumpTask();
        mod.runUserTask(task, () -> {
            if (task.jumped()) JumpLog.record();
            finish();
        });
    }
}
