package gg.kai.body.api;

import java.util.Set;

/** Was ueber die Schnittstelle in den Koerper darf. */
public final class Commands {
    private static final Set<String> KNOWN = Set.of("get", "give", "goto", "follow", "food", "build", "take", "store", "protect", "replant", "sleep", "wear", "hold", "takeoff", "equip", "place", "kill", "gotomob", "jump", "lookchest", "sortchest", "harvest", "plantseeds", "digarea", "clearstone", "fillhole", "buildwall", "buildbridge", "buildportal", "usedoor", "uselever", "findvillage", "explore", "breed", "feed", "tame", "fish", "trade", "enchant", "brew", "light");

    private Commands() {
    }

    /** Genau ein bekannter Befehl. AltoClef trennt mehrere mit Semikolon. */
    public static boolean allowed(String command) {
        return command != null && command.matches("[a-z]+( [\\w.:\\[\\], -]+)?") && KNOWN.contains(command.split(" ")[0]);
    }

    /** Nichts, was Server oder AltoClef als Befehl lesen. Minecraft erlaubt 256 Zeichen, davon gehen Name und "msg" ab. */
    public static boolean chatOk(String text) {
        return text != null && !text.isBlank() && text.length() <= 200 && !text.matches("(?s)\\s*[@/#].*")
                && text.chars().noneMatch(c -> c < ' ' || c == 127 || c == '§');
    }

    public static boolean nameOk(String name) {
        return name != null && name.matches("\\w{1,16}");
    }
}
