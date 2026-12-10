import { describe, expect, it } from "vitest";

import { activityText, agentLogLine, clientPhase, itemName, plainDisconnect, plainItems, plainResult } from "../entry";

describe("clientPhase", () => {
  it("mappt die drei Zustände der Client-API", () => {
    expect(clientPhase({ phase: "PLAY" })).toBe("play");
    expect(clientPhase({ phase: "CONNECTING" })).toBe("connecting");
    expect(clientPhase({ phase: "DISCONNECTED" })).toBe("disconnected");
    expect(clientPhase(null)).toBe("connecting");
    expect(clientPhase({ phase: "unbekannt" })).toBe("connecting");
  });
});

describe("plainDisconnect", () => {
  it("erklärt die Whitelist statt den rohen Text zu zeigen", () => {
    expect(plainDisconnect("You are not white-listed on this server!")).toContain("Whitelist");
  });

  it("nennt Ban, volle Server und Versionskonflikt", () => {
    expect(plainDisconnect("You are banned from this server")).toContain("gesperrt");
    expect(plainDisconnect("server is full")).toContain("voll");
    expect(plainDisconnect("Outdated client! Please use 26.3")).toContain("Version");
  });

  it("ohne Grund bleibt der Satz neutral", () => {
    expect(plainDisconnect(null)).toContain("noch nicht auf dem Server");
  });
});

describe("agentLogLine", () => {
  it("übersetzt Werkzeug-Aufrufe mit Koordinaten", () => {
    expect(agentLogLine('[tool] goto {"x": 12, "y": 70, "z": -4} -> {"detail":"goto 12 70 -4"}')).toEqual({
      kind: "tool",
      text: "Gehe zu 12, 70, -4.",
    });
    expect(agentLogLine('[tool] mine {"x":1,"y":2,"z":3} -> {"id":"minecraft:stone"}')).toEqual({
      kind: "tool",
      text: "Baue den Block bei 1, 2, 3 ab.",
    });
    expect(agentLogLine('[tool] chat {"text":"Hallo"} -> {"ok":true}')).toEqual({
      kind: "tool",
      text: "Sage: „Hallo“",
    });
  });

  it("zeigt Endantwort und Ergebnis", () => {
    expect(agentLogLine("[agent] final: Ich habe drei Blöcke abgebaut.")).toEqual({
      kind: "final",
      text: "Ich habe drei Blöcke abgebaut.",
    });
    expect(agentLogLine("PASS: block at 1,2,3 is minecraft:air")).toEqual({
      kind: "result",
      text: "Geschafft · dort ist jetzt Luft (1, 2, 3).",
    });
    expect(agentLogLine("FAIL: block at 1,2,3 is minecraft:stone")).toEqual({
      kind: "result",
      text: "Nicht geschafft · dort ist Stein (1, 2, 3).",
    });
  });

  it("zeigt den Fortschritt vor dem Spielbeitritt als Notiz", () => {
    expect(agentLogLine("[agent] warte auf den Server …")).toEqual({ kind: "note", text: "warte auf den Server …" });
    expect(agentLogLine("[agent] verbunden als SuperAnii")).toEqual({ kind: "note", text: "verbunden als SuperAnii" });
    // C5: der englische Server-Grund wird erklärt, nicht zitiert.
    expect(agentLogLine("[agent] Server hat den Client abgelehnt: You are not white-listed")?.text).toContain("Whitelist");
  });

  it("erklärt den fehlenden API-Schlüssel im Klartext", () => {
    expect(agentLogLine("FAIL: no API key (DEEPSEEK_API_KEY)")?.text).toContain("API-Schlüssel");
  });

  it("verwirft Zeilen, die nichts aussagen", () => {
    expect(agentLogLine("   ")).toBeNull();
    expect(agentLogLine("irgendeine Debug-Ausgabe")).toBeNull();
  });
});

describe("activityText", () => {
  it("macht aus dem Client-Detail eine Tätigkeit", () => {
    expect(activityText("goto 12 70 -4")).toBe("geht zu 12, 70, -4");
    expect(activityText("walk to 1 2 3")).toBe("läuft zu 1, 2, 3");
    expect(activityText("mine 4 5 6")).toBe("baut den Block bei 4, 5, 6 ab");
    expect(activityText("stopped")).toBeNull();
    expect(activityText("no player (menu or connecting)")).toBeNull();
  });
});

describe("plainResult (C3)", () => {
  it("macht aus dem Sammel-Ergebnis einen deutschen Satz", () => {
    expect(plainResult(true, "2/2 minecraft:sand gesammelt")).toBe("2 von 2 Sand gesammelt.");
    expect(plainResult(true, "2/2 minecraft:sand gesammelt (vorher 0)")).toBe("2 von 2 Sand gesammelt.");
    expect(plainResult(true, "3/1 minecraft:dirt gesammelt")).toBe("3 von 1 Erde gesammelt.");
  });

  it("sagt bei Freitext-Aufgaben ehrlich, dass nichts geprüft wurde", () => {
    expect(plainResult(true, "no verification requested")).toBe("der Agent hat seine Aufgabe beendet.");
    expect(plainResult(true, "keine Prüfung angefordert")).toBe("der Agent hat seine Aufgabe beendet.");
  });

  it("übersetzt Zeitüberschreitung und Server-Ablehnung", () => {
    expect(plainResult(false, "timeout mining oak_log (still Block{minecraft:oak_log}[axis=y])")).toBe(
      "Eichenstamm ließ sich nicht abbauen (Zeit abgelaufen).",
    );
    expect(plainResult(false, "Der Server hat den Client abgelehnt: You are not white-listed on this server!")).toContain(
      "Whitelist",
    );
  });

  it("lässt keinen Namensraum und kein Raw-JSON stehen", () => {
    const text = plainResult(false, 'something failed {"error":"minecraft:stone"}');
    expect(text).not.toContain("minecraft:");
    expect(text).not.toContain("{\"");
  });
});

describe("plainItems", () => {
  it("nennt Blöcke deutsch, auch unbekannte IDs ohne Namensraum", () => {
    expect(itemName("minecraft:oak_log")).toBe("Eichenstamm");
    expect(itemName("minecraft:cherry_planks")).toBe("cherry planks");
    expect(plainItems("sammle 2 minecraft:sand")).toBe("sammle 2 Sand");
  });
});
