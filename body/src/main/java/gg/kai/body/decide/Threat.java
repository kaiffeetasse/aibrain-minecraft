package gg.kai.body.decide;

/** U3: erst wehren, essen oder fliehen? */
public final class Threat {
    public static final double CLOSE = 6;

    public enum Action { FIGHT, FLEE, EAT, NONE }

    private Threat() {
    }

    /** @param enemyClose ein Gegner ist nah genug fuer einen Nahkampf */
    public static Action choose(boolean enemyClose, boolean wantsToEat, float health, boolean hasWeapon) {
        if (!enemyClose) return wantsToEat ? Action.EAT : Action.NONE;
        if (health <= 6 || !hasWeapon) return Action.FLEE;
        return Action.FIGHT;
    }
}
