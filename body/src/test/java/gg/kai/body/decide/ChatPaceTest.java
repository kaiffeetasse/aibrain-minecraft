package gg.kai.body.decide;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

class ChatPaceTest {
    /** So zaehlt der Server: 20 je Nachricht, 1 je Tick zurueck, ueber 200 fliegt der Spieler raus. */
    private static int highestServerCount(int ticks) {
        ChatPace pace = new ChatPace();
        int count = 0, highest = 0;
        for (int tick = 0; tick < ticks; tick++) {
            pace.tick();
            count = Math.max(0, count - 1);
            if (pace.maySend()) {
                pace.sent();
                count += 20;
            }
            highest = Math.max(highest, count);
        }
        return highest;
    }

    @Test
    void neverGetsKicked() {
        assertTrue(highestServerCount(20_000) <= 160);
    }

    @Test
    void aConversationIsNeverHeldBack() {
        ChatPace pace = new ChatPace();
        for (int message = 0; message < 100; message++) {
            assertTrue(pace.maySend(), "Nachricht " + message);
            pace.sent();
            for (int tick = 0; tick < 25; tick++) pace.tick();
        }
    }

    @Test
    void afterABurstTheNextOneWaitsOneSecond() {
        ChatPace pace = new ChatPace();
        int burst = 0;
        while (pace.maySend()) {
            pace.sent();
            burst++;
        }
        assertEquals(8, burst);
        for (int tick = 0; tick < 19; tick++) pace.tick();
        assertFalse(pace.maySend());
        pace.tick();
        assertTrue(pace.maySend());
    }
}
