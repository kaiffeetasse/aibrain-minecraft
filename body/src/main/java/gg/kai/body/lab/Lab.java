package gg.kai.body.lab;

import adris.altoclef.AltoClef;
import adris.altoclef.multiversion.item.ItemVer;
import adris.altoclef.tasks.movement.FastTravelTask;
import adris.altoclef.tasks.speedrun.KillEnderDragonTask;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import net.minecraft.client.network.ClientPlayerEntity;
import net.minecraft.util.math.BlockPos;

/**
 * Nur fuer Testlabor und Testlaeufe, eingeschaltet mit -Dbody.lab=true. Fuehrt Befehle aus altoclef/command.txt aus
 * und schreibt Messzeilen: [lab] bereit/Befehl/Aufgabe, [eat] je Tick beim Essen, [dmg] je Treffer.
 */
public final class Lab {
    private static final boolean ON = Boolean.getBoolean("body.lab");
    private static final Path COMMAND = Path.of("altoclef/command.txt");
    private static int ticks;
    private static float lastHealth = 20;
    private static String lastTasks = "";

    private Lab() {
    }

    public static void tick(AltoClef mod) {
        if (!ON) return;
        if (!AltoClef.inGame()) {
            ticks = 0;
            return;
        }
        ticks++;
        if (ticks == 100) System.out.println("[lab] bereit");
        if (ticks >= 100 && ticks % 10 == 0) runCommand();
        if (ticks % 200 == 0) {
            String tasks = mod.getUserTaskChain().getTasks().toString();
            if (!tasks.equals(lastTasks)) System.out.println("[lab] Aufgabe " + tasks);
            lastTasks = tasks;
        }
        damage(mod, mod.getPlayer());
        eating(mod, mod.getPlayer());
    }

    private static void runCommand() {
        try {
            if (!Files.exists(COMMAND)) return;
            String command = Files.readString(COMMAND).trim();
            Files.delete(COMMAND);
            System.out.println("[lab] Befehl " + command);
            if (command.startsWith("schnellreise ")) fastTravel(command.split(" "));
            else if (command.equals("drache")) AltoClef.getInstance().runUserTask(new KillEnderDragonTask());
            else AltoClef.getCommandExecutor().execute(command);
        } catch (IOException e) {
            System.out.println("[lab] Befehl nicht lesbar: " + e);
        }
    }

    /** "schnellreise x z": durch den Nether zu diesem Ort in der Oberwelt, wie auf dem Weg zur Festung. */
    private static void fastTravel(String[] words) {
        BlockPos target = new BlockPos(Integer.parseInt(words[1]), 0, Integer.parseInt(words[2]));
        AltoClef.getInstance().runUserTask(new FastTravelTask(target, true));
    }

    private static void damage(AltoClef mod, ClientPlayerEntity p) {
        float health = p.getHealth();
        if (health < lastHealth) {
            var source = p.getRecentDamageSource();
            var attacker = source == null ? null : source.getAttacker();
            System.out.println("[dmg] " + lastHealth + " -> " + health + " by " + (source == null ? "?" : source.getName())
                    + (attacker == null ? "" : "/" + attacker.getType().getUntranslatedName())
                    + " at " + p.getBlockPos().toShortString()
                    + " food=" + p.getHungerManager().getFoodLevel() + " hand=" + p.getMainHandStack().getItem()
                    + " inLava=" + p.isInLava() + " onFire=" + p.isOnFire()
                    + " shielding=" + mod.getMobDefenseChain().isShielding() + " chain=" + chain(mod));
        }
        lastHealth = health;
    }

    private static void eating(AltoClef mod, ClientPlayerEntity p) {
        if (!mod.getFoodChain().needsToEat() && !mod.getFoodChain().isTryingToEat()) return;
        System.out.println("[eat] t=" + ticks + " hp=" + p.getHealth() + " food=" + p.getHungerManager().getFoodLevel()
                + " hand=" + p.getMainHandStack().getItem()
                + " biting=" + (p.isUsingItem() && ItemVer.isFood(p.getActiveItem())) + " left=" + p.getItemUseTimeLeft()
                + " shielding=" + mod.getMobDefenseChain().isShielding() + " chain=" + chain(mod));
    }

    private static String chain(AltoClef mod) {
        var chain = mod.getTaskRunner().getCurrentTaskChain();
        return chain == null ? "-" : chain.getName();
    }
}
