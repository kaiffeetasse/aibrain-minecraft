package gg.kai.body.decide;

/** Was tut der Bot mit wenig Leben? Nur ausweichen oder fliehen, wenn es etwas gibt, wovor. */
public final class Wounded {
    /** Bis hierhin gilt der Bot als verletzt, das sind fuenf Herzen. */
    private static final float LOW = 10;

    private Wounded() {
    }

    /**
     * @param health          Leben, 0 bis 20
     * @param hasShield       ein Schild ist dabei
     * @param projectileClose ein Geschoss trifft gleich
     */
    public static boolean dodge(float health, boolean hasShield, boolean projectileClose) {
        return health <= LOW && !hasShield && projectileClose;
    }

    /** @param enemyInSight ein Gegner ist in der Naehe und sieht den Bot */
    public static boolean flee(float health, boolean enemyInSight) {
        return health <= LOW && enemyInSight;
    }
}
