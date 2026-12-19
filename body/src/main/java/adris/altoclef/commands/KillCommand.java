package adris.altoclef.commands;

import adris.altoclef.AltoClef;
import adris.altoclef.commandsystem.ArgParser;
import adris.altoclef.commandsystem.Command;
import adris.altoclef.commandsystem.args.IntArg;
import adris.altoclef.commandsystem.args.StringArg;
import adris.altoclef.commandsystem.exception.CommandException;
import adris.altoclef.commandsystem.exception.RuntimeCommandException;
import gg.kai.body.KillLog;
import gg.kai.body.KillMobsTask;
import gg.kai.body.decide.Mobs;
import java.util.Locale;
import net.minecraft.entity.EntityType;
import net.minecraft.registry.Registries;
import net.minecraft.util.Identifier;

/** U3.3: toetet wilde Tiere. Spieler werden nie angenommen. */
public class KillCommand extends Command {
    public KillCommand() throws CommandException {
        super("kill", "Kills a number of wild mobs, never players or tamed/named animals",
                new StringArg("mob"), new IntArg("count"));
    }

    @Override
    protected void call(AltoClef mod, ArgParser parser) throws CommandException {
        String mob = parser.get(String.class).toLowerCase(Locale.ROOT);
        int count = parser.get(Integer.class);
        if (!Mobs.allowed(mob)) {
            throw new RuntimeCommandException("Das darf ich nicht angreifen: " + mob);
        }
        if (count < 1 || count > 100) throw new RuntimeCommandException("Wie viele, 1 bis 100?");
        EntityType<?> type = Registries.ENTITY_TYPE.get(Identifier.ofVanilla(mob));
        if (type == null || type == EntityType.PLAYER) {
            throw new RuntimeCommandException("Kenne ich nicht: " + mob);
        }
        String canonical = Registries.ENTITY_TYPE.getId(type).getPath();
        KillMobsTask task = new KillMobsTask(type, canonical, count);
        mod.runUserTask(task, () -> {
            if (task.killed() >= count) KillLog.record(canonical, task.killed());
            finish();
        });
    }
}
