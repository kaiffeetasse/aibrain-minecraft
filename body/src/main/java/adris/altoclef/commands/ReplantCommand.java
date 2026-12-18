package adris.altoclef.commands;

import adris.altoclef.AltoClef;
import adris.altoclef.commandsystem.ArgParser;
import adris.altoclef.commandsystem.Command;
import adris.altoclef.commandsystem.exception.CommandException;
import adris.altoclef.tasks.resources.ReplantTask;

/** B4: wo er Baeume gefaellt hat, pflanzt er nach. */
public class ReplantCommand extends Command {
    public ReplantCommand() {
        super("replant", "Plants a sapling where the bot cut down a tree");
    }

    @Override
    protected void call(AltoClef mod, ArgParser parser) throws CommandException {
        mod.runUserTask(new ReplantTask(), this::finish);
    }
}
