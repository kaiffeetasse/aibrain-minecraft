package gg.kai.body.api;

import java.util.ArrayDeque;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/** Die letzten Chatzeilen mit fortlaufender Nummer. Wer zu selten fragt, verpasst die aeltesten. */
public final class Events {
    private final int capacity;
    private final ArrayDeque<Map<String, Object>> entries = new ArrayDeque<>();
    private long next;

    public Events(int capacity) {
        this.capacity = capacity;
    }

    public synchronized void add(String from, String text, boolean whisper) {
        Map<String, Object> entry = new LinkedHashMap<>();
        entry.put("nr", next++);
        entry.put("von", from);
        entry.put("text", text);
        entry.put("fluestern", whisper);
        entries.add(entry);
        if (entries.size() > capacity) entries.removeFirst();
    }

    /** Nummer, die der naechste Eintrag bekommt. */
    public synchronized long next() {
        return next;
    }

    public synchronized List<Map<String, Object>> since(long number) {
        return entries.stream().filter(entry -> (long) entry.get("nr") >= number).toList();
    }
}
