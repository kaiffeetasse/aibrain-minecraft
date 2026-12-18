package gg.kai.body.decide;

/** Flugbahn eines Pfeils aus dem voll gespannten Bogen, ohne Streuung. */
public final class Bow {
    private static final double SPEED = 3;
    private static final double DRAG = 0.99;
    private static final double GRAVITY = 0.05;
    /** Der Pfeil startet knapp unter den Augen. */
    private static final double START = -0.1;
    private static final double STEEPEST = 60;

    private Bow() {
    }

    /** @return Hoehe ueber den Augen in dieser Entfernung. Winkel in Grad, nach oben positiv */
    public static double heightAt(double pitch, double distance) {
        double forward = SPEED * Math.cos(Math.toRadians(pitch));
        double up = SPEED * Math.sin(Math.toRadians(pitch));
        double x = 0;
        double y = START;
        for (int tick = 0; tick < 200; tick++) {
            if (x + forward >= distance) return y + up * (distance - x) / forward;
            x += forward;
            y += up;
            forward *= DRAG;
            up = up * DRAG - GRAVITY;
        }
        return Double.NEGATIVE_INFINITY;
    }

    /** @return Flugzeit in Ticks bis zu dieser Entfernung, aufgerundet auf ganze Ticks */
    public static int ticks(double pitch, double distance) {
        double forward = SPEED * Math.cos(Math.toRadians(pitch));
        double up = SPEED * Math.sin(Math.toRadians(pitch));
        double x = 0;
        for (int tick = 0; tick < 200; tick++) {
            if (x + forward >= distance) return tick + 1;
            x += forward;
            forward *= DRAG;
            up = up * DRAG - GRAVITY;
        }
        return 200;
    }

    /** @return flachster Winkel, der dieses Ziel trifft, oder NaN, wenn es zu weit oder zu hoch ist */
    public static double pitch(double distance, double height) {
        for (double high = -89; high <= STEEPEST; high++) {
            if (heightAt(high, distance) < height) continue;
            double low = high - 1;
            for (int i = 0; i < 12; i++) {
                double middle = (low + high) / 2;
                if (heightAt(middle, distance) < height) low = middle;
                else high = middle;
            }
            return high;
        }
        return Double.NaN;
    }
}
