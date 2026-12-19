package adris.altoclef.commands;

import adris.altoclef.AltoClef;
import adris.altoclef.commandsystem.ArgParser;
import adris.altoclef.commandsystem.Command;
import adris.altoclef.commandsystem.exception.CommandException;
import adris.altoclef.tasks.misc.SleepThroughNightTask;

/** U9.3: in einem Bett in der Naehe schlafen oder selbst eines setzen. */
public class SleepCommand extends Command {
    public SleepCommand() throws CommandException {
        super("sleep", "Sleeps in a nearby bed or places a bed and sleeps");
    }

    @Override
    protected void call(AltoClef mod, ArgParser parser) throws CommandException {
        mod.runUserTask(new SleepThroughNightTask(), this::finish);
    }
}
