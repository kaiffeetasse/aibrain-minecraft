/**
 * WEB-7 AC4: a command palette is only useful if typing narrows the list
 * predictably. The matching lives in a pure function so the behaviour is
 * testable without a DOM: every whitespace-separated token must appear in the
 * label or one of its keywords, in any order ("zu läufe" == "läufe zu").
 */
export type PaletteItem = {
  id: string;
  label: string;
  hint?: string;
  keywords?: string[];
  group: "Gehe zu" | "Aktion";
};

export function filterItems<T extends PaletteItem>(items: T[], query: string): T[] {
  const tokens = query.toLowerCase().split(/\s+/).filter(Boolean);
  if (tokens.length === 0) return items;
  return items.filter((item) => {
    const haystack = [item.label, item.hint ?? "", ...(item.keywords ?? [])].join(" ").toLowerCase();
    return tokens.every((token) => haystack.includes(token));
  });
}

/** Wrap-around cursor so ArrowDown at the end jumps to the first row. */
export function moveCursor(current: number, delta: number, length: number): number {
  if (length === 0) return 0;
  return (current + delta + length) % length;
}
