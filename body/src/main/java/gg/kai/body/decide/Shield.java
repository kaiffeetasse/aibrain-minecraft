package gg.kai.body.decide;

/** Wann hebt der Bot den Schild gegen Geschosse? */
public final class Shield {
    private Shield() {
    }

    /**
     * @param allowed         Ausweichen vor Geschossen ist eingeschaltet
     * @param hasShield       ein Schild ist dabei
     * @param coolingDown     der Schild wurde gerade mit einer Axt weggeschlagen
     * @param canStop         der Bot darf stehen bleiben, er ist nicht mitten im Sprung
     * @param potionFlying    ein Wurftrank fliegt, dagegen hilft kein Schild
     * @param projectileClose ein Geschoss trifft gleich
     * @param biting          ein Bissen laeuft
     */
    public record Situation(boolean allowed, boolean hasShield, boolean coolingDown, boolean canStop,
                            boolean potionFlying, boolean projectileClose, boolean biting) {
    }

    /**
     * Ein Bissen dauert 1,6 Sekunden und ist ganz verloren, wenn das Essen die Hand verlaesst. Schuetzen schiessen
     * schneller nach. Wer dann jedes Mal den Schild hebt, isst nie und stirbt.
     */
    public static boolean raise(Situation s) {
        return s.allowed && s.hasShield && s.projectileClose && s.canStop
                && !s.biting && !s.coolingDown && !s.potionFlying;
    }
}
