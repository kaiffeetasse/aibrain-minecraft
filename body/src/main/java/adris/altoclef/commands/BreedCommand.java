package adris.altoclef.commands;

import adris.altoclef.AltoClef;
import adris.altoclef.commandsystem.ArgParser;
import adris.altoclef.commandsystem.Command;
import adris.altoclef.commandsystem.args.StringArg;
import adris.altoclef.commandsystem.exception.CommandException;
import adris.altoclef.commandsystem.exception.RuntimeCommandException;
import gg.kai.body.AnimalActionTask;
import gg.kai.body.AnimalLog;
import java.util.Locale;
import java.util.Set;
import net.minecraft.entity.EntityType;
import net.minecraft.item.Item;

/** B7.4: Breed command. */
public class BreedCommand extends Command {
    private static final Set<String> ALLOWED = Set.of("cow", "sheep", "pig", "chicken", "rabbit");

    public BreedCommand() throws CommandException {
        super("breed", "Breed nearby animals", new StringArg("mob"));
    }

    @Override
    protected void call(AltoClef mod, ArgParser parser) throws CommandException {
        String mob = parser.get(String.class).toLowerCase(Locale.ROOT);
        if (!ALLOWED.contains(mob)) throw new RuntimeCommandException("Kenne ich nicht: " + mob);
        EntityType<?> type = switch (mob) {
            case "cow" -> EntityType.COW;
            case "sheep" -> EntityType.SHEEP;
            case "pig" -> EntityType.PIG;
            case "chicken" -> EntityType.CHICKEN;
            case "wolf" -> EntityType.WOLF;
            default -> null;
        };
        if (type == null) throw new RuntimeCommandException("Kenne ich nicht: " + mob);
        Item item = AnimalActionTask.feedItem(type);
        if (!mod.getItemStorage().hasItem(item)) throw new RuntimeCommandException("Ich habe kein Futter dabei.");
        AnimalActionTask task = new AnimalActionTask(AnimalActionTask.Action.BREED, type, mob);
        mod.runUserTask(task, () -> {
            if (task.isFinished()) AnimalLog.record(task.actionName(), task.mobName(), task.resultCount(), task.resultPos());
            finish();
        });
    }
}
