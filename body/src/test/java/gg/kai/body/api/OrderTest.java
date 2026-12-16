package gg.kai.body.api;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;

import org.junit.jupiter.api.Test;

class OrderTest {
    private final Order order = new Order();

    @Test
    void startsFree() {
        assertEquals("frei", order.view().get("status"));
    }

    @Test
    void runsAndFinishes() {
        order.start("a1", "get log 3");
        assertEquals("laeuft", order.view().get("status"));
        order.finish("a1");
        assertEquals("fertig", order.view().get("status"));
        assertEquals("a1", order.view().get("id"));
    }

    @Test
    void firstReportCounts() {
        order.start("a1", "get quatsch");
        order.fail("a1", "gibt es nicht");
        order.finish("a1"); // AltoClef meldet nach einem Fehler trotzdem noch ein Ende
        assertEquals("fehler", order.view().get("status"));
        assertEquals("gibt es nicht", order.view().get("grund"));
    }

    @Test
    void oldOrderCannotEndTheNewOne() {
        order.start("a1", "get log 3");
        order.start("a2", "get dirt 3");
        order.finish("a1");
        order.fail("a1", "alt");
        assertEquals("laeuft", order.view().get("status"));
        assertEquals("a2", order.view().get("id"));
    }

    @Test
    void stopIsNotDone() {
        order.start("a1", "get log 3");
        order.stop();
        order.finish("a1"); // das Anhalten loest in AltoClef dieselbe Meldung aus wie ein Erfolg
        assertEquals("gestoppt", order.view().get("status"));
        assertNull(order.view().get("grund"));
    }

    @Test
    void stopWithoutOrderStaysFree() {
        order.stop();
        assertEquals("frei", order.view().get("status"));
    }
}
