package gg.kai.body.api;

import java.util.LinkedHashMap;
import java.util.Map;

/** Der eine Befehl, den das Gehirn gerade gegeben hat. Die erste Meldung zu einem Befehl zaehlt, spaetere nicht. */
public final class Order {
    private String id;
    private String command;
    private String status = "frei";
    private String reason;

    public synchronized void start(String id, String command) {
        this.id = id;
        this.command = command;
        status = "laeuft";
        reason = null;
    }

    public synchronized void finish(String id) {
        end(id, "fertig", null);
    }

    public synchronized void fail(String id, String reason) {
        end(id, "fehler", reason);
    }

    public synchronized void stop() {
        end(id, "gestoppt", null);
    }

    private void end(String id, String status, String reason) {
        if (!this.status.equals("laeuft") || !id.equals(this.id)) return;
        this.status = status;
        this.reason = reason;
    }

    public synchronized Map<String, Object> view() {
        Map<String, Object> view = new LinkedHashMap<>();
        view.put("id", id);
        view.put("befehl", command);
        view.put("status", status);
        view.put("grund", reason);
        return view;
    }
}
