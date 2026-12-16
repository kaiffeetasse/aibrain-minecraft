package gg.kai.body.decide;

/** Wie schnell darf der Bot schreiben? Rechnet mit, was der Server zaehlt, und bleibt sicher unter dem Rauswurf. */
public final class ChatPace {
    private static final int PER_MESSAGE = 20;
    private static final int LIMIT = 160; // der Server wirft ab 200 raus, der Rest ist Reserve fuer Verzoegerungen

    private int count;

    public void tick() {
        if (count > 0) count--;
    }

    public boolean maySend() {
        return count + PER_MESSAGE <= LIMIT;
    }

    public void sent() {
        count += PER_MESSAGE;
    }
}
