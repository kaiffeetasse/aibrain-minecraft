package gg.kai.body.decide;

import java.util.Set;

/** U3.3: Wen darf der Toete-Befehl angreifen? Niemals Spieler, gezähmte oder benannte Tiere. */
public final class Mobs {
    private static final Set<String> ALLOWED = Set.of(
            "cow", "zombie", "sheep", "pig", "chicken", "rabbit", "horse", "skeleton", "creeper",
            "spider", "enderman", "villager");

    private Mobs() {
    }

    public static boolean allowed(String mob) {
        return mob != null && ALLOWED.contains(mob.toLowerCase(java.util.Locale.ROOT));
    }

    public static boolean mayAttack(boolean player, boolean tamed, boolean named, boolean alive) {
        return alive && !player && !tamed && !named;
    }
}
