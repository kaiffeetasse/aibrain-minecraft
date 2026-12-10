/**
 * Übersetzt die rohen Ereignisse des Agenten (`tool_call`, `tool_result`, …) in
 * etwas, das ein Mensch lesen kann. Der Tester hat zu Recht moniert, dass rohes
 * JSON und englische Typen im UI stehen (2026-12-10).
 */
type Event = { type: string; data?: Record<string, unknown> };

const LABEL: Record<string, string> = {
  task_started: "Aufgabe gestartet",
  tool_call: "Schritt",
  tool_result: "Ergebnis",
  task_finished: "Fertig",
  bot_died: "Bot gestorben",
};

const TOOL_DE: Record<string, string> = {
  get_state: "Position prüfen",
  scan_blocks: "Blöcke suchen",
  inventory: "Inventar prüfen",
  move_to: "Laufen",
  mine_block: "Block abbauen",
  mine_nearest: "Blöcke abbauen",
  mine_resource: "Ressource abbauen",
  gather_wood: "Holz sammeln",
  craft: "Handwerk",
  ensure_item: "Item besorgen",
  obtain_item: "Item besorgen",
  place_block: "Block setzen",
  build_box: "Bauen",
  chat: "Chat",
  find_entities: "Umgebung suchen",
  locate_biome: "Biom suchen",
  attack: "Kampf",
  eat: "Essen",
  equip: "Ausrüsten",
  collect_items: "Items aufheben",
  finish: "Abschluss",
  guide_search: "Guide suchen",
  guide_read: "Guide lesen",
};

export function eventLabel(type: string): string {
  return LABEL[type] ?? "Aktivität";
}

/** Ein Satz für die Zeile; ohne JSON, höchstens 120 Zeichen. */
export function eventText(event: Event): string {
  const data = event.data ?? {};
  const clip = (value: string) => (value.length > 120 ? `${value.slice(0, 117)}…` : value);

  if (event.type === "tool_call" && typeof data.name === "string") {
    return TOOL_DE[data.name] ?? data.name;
  }
  if (event.type === "tool_result") {
    const ok = data.ok !== false;
    const text = typeof data.text === "string" ? data.text : "";
    const short = text.includes('"error"')
      ? (text.match(/"error"\s*:\s*"([^"]{3,80})"/)?.[1] ?? "")
      : "";
    return ok ? "hat geklappt" : short ? `fehlgeschlagen: ${short}` : "fehlgeschlagen";
  }
  if (event.type === "task_finished") {
    const ok = data.ok !== false;
    const summary = typeof data.summary === "string" ? data.summary : "";
    return clip(ok ? summary || "erledigt" : summary || "nicht geschafft");
  }
  if (event.type === "task_started" && typeof data.text === "string") {
    return clip(data.text);
  }
  if (event.type === "bot_died" && typeof data.text === "string") {
    return clip(data.text);
  }
  return typeof data.text === "string" ? clip(data.text) : "";
}
