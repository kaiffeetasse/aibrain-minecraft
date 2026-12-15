import colors from "./block-colors.json";

/**
 * Kartenfarben aus den echten Block-Texturen (PrismarineJS/minecraft-assets,
 * Version 26.1): Mittelwert je Textur, erzeugt beim Bauen des Katalogs.
 * Graustufen-Texturen mit Biome-Tönung (Gras, Wasser, Laub, Schilf) haben
 * feste Farbwerte, weil ihr Bild selbst grau ist.
 */

const TABLE = colors as Record<string, string>;

/** Hex-Farbe für eine Block-ID wie `minecraft:mud`; null, wenn keine bekannt ist. */
export function blockColor(blockId: string): string | null {
  const name = blockId.replace(/^minecraft:/, "").toLowerCase();
  return TABLE[name] ?? null;
}

export function paletteColors(palette: string[]): (string | null)[] {
  return palette.map((id) => blockColor(id));
}
