package gg.kai.body.decide;

import java.util.Comparator;
import java.util.List;

/** B3: Wer greift den Spieler an, den der Bot beschuetzt? */
public final class Bodyguard {
    /** So weit um den Spieler sieht er nach. */
    public static final double RANGE = 16;
    /** So nah am Spieler ist jedes Monster eine Gefahr, auch wenn es noch nicht zuschlaegt. */
    public static final double CLOSE = 3;
    /** Nimmt der Spieler Schaden, war es ein Monster in dieser Naehe. */
    public static final double HURT_NEAR = 4;

    private Bodyguard() {
    }

    /**
     * @param id        Nummer in der Welt
     * @param hostile   Monster. Neutrale wie Endermen nur, wenn sie gerade angreifen
     * @param attacking hat ein Ziel, die Arme sind oben
     * @param toPlayer  Abstand zum beschuetzten Spieler
     * @param toBot     Abstand zum Bot
     */
    public record Mob(int id, boolean hostile, boolean attacking, double toPlayer, double toBot) {
    }

    /** Greift dieses Tier den Spieler an? Wer naeher am Bot ist und angreift, meint den Bot. */
    public static boolean attacks(Mob mob, boolean playerHurt) {
        if (!mob.hostile || mob.toPlayer > RANGE) return false;
        if (mob.toPlayer <= CLOSE) return true;
        if (playerHurt && mob.toPlayer <= HURT_NEAR) return true;
        return mob.attacking && mob.toPlayer <= mob.toBot;
    }

    /** Der naechste am Spieler zuerst. -1: keiner. */
    public static int target(List<Mob> mobs, boolean playerHurt) {
        return mobs.stream().filter(mob -> attacks(mob, playerHurt))
                .min(Comparator.comparingDouble(Mob::toPlayer)).map(Mob::id).orElse(-1);
    }
}
