package gg.kai.body.api;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;

class EventsTest {
    @Test
    void deliversOnlyWhatIsNew() {
        Events events = new Events(10);
        events.add("Kai", "hallo", false);
        long seen = events.next();
        events.add("Kai", "stopp", true);
        List<Map<String, Object>> fresh = events.since(seen);
        assertEquals(1, fresh.size());
        assertEquals("stopp", fresh.getFirst().get("text"));
        assertEquals(true, fresh.getFirst().get("fluestern"));
        assertTrue(events.since(events.next()).isEmpty());
    }

    @Test
    void forgetsTheOldestAndKeepsCounting() {
        Events events = new Events(3);
        for (int i = 0; i < 5; i++) events.add("Kai", "nr" + i, false);
        assertEquals(List.of("nr2", "nr3", "nr4"), events.since(0).stream().map(e -> e.get("text")).toList());
        assertEquals(5, events.next());
    }
}
