import { describe, expect, it } from "vitest";

import { filterItems, moveCursor, type PaletteItem } from "../palette";

const items: PaletteItem[] = [
  { id: "dashboard", label: "Zu Übersicht", keywords: ["dashboard", "status"], group: "Gehe zu" },
  { id: "runs", label: "Zu Läufen", keywords: ["labor", "kosten"], group: "Gehe zu" },
  { id: "spawn", label: "Bot spawnen", keywords: ["start", "spieler"], group: "Aktion" },
];

describe("command palette matching", () => {
  it("returns everything for an empty query", () => {
    expect(filterItems(items, "   ")).toHaveLength(3);
  });

  it("matches label words in any order", () => {
    expect(filterItems(items, "läufe zu").map((item) => item.id)).toEqual(["runs"]);
    expect(filterItems(items, "zu läufe").map((item) => item.id)).toEqual(["runs"]);
  });

  it("matches keywords", () => {
    expect(filterItems(items, "kosten").map((item) => item.id)).toEqual(["runs"]);
    expect(filterItems(items, "spieler").map((item) => item.id)).toEqual(["spawn"]);
  });

  it("returns nothing when a token is missing", () => {
    expect(filterItems(items, "läufe spawn")).toEqual([]);
  });
});

describe("cursor", () => {
  it("wraps in both directions", () => {
    expect(moveCursor(2, 1, 3)).toBe(0);
    expect(moveCursor(0, -1, 3)).toBe(2);
    expect(moveCursor(0, 1, 0)).toBe(0);
  });
});
