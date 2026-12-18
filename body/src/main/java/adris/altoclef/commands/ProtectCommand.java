package adris.altoclef.commands;

import adris.altoclef.AltoClef;
import adris.altoclef.commandsystem.ArgParser;
import adris.altoclef.commandsystem.Command;
import adris.altoclef.commandsystem.args.StringArg;
import adris.altoclef.commandsystem.exception.CommandException;
import adris.altoclef.tasks.entity.ProtectPlayerTask;

/** B3: beim Spieler bleiben und abwehren, was ihn angreift. */
public class ProtectCommand extends Command {
    public ProtectCommand() throws CommandException {
        super("protect", "Stays with a player and fights whatever attacks them", new StringArg("username"));
    }

    @Override
    protected void call(AltoClef mod, ArgParser parser) throws CommandException {
        mod.runUserTask(new ProtectPlayerTask(parser.get(String.class)), this::finish);
    }
}
