"use client";

/**
 * Minecraft-Inventar als Slot-Raster: 9 Spalten, 3 Reihen Rucksack, Icons aus
 * den Original-Texturen (`/api/mc-icon/<id>`, PrismarineJS/minecraft-assets).
 * Die Client-API liefert nur Mengen je Item, keine Slots — deshalb ein Slot je
 * Item-Typ, sortiert nach Menge, leere Slots füllen die Reihen auf.
 */

const SLOTS = 27;

function pretty(id: string): string {
  return id
    .split("_")
    .map((word) => (word ? word[0].toUpperCase() + word.slice(1) : word))
    .join(" ");
}

export function McInventory({ items }: { items: Record<string, number> }) {
  const entries = Object.entries(items)
    .filter(([, count]) => count > 0)
    .sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]));
  const total = entries.reduce((sum, [, count]) => sum + count, 0);
  const rows = Math.max(3, Math.ceil(entries.length / 9));
  const slotCount = rows * 9;

  return (
    <div className="flex flex-col gap-2.5">
      <div className="flex items-baseline justify-between text-[11.5px] text-muted">
        <span>
          {entries.length} {entries.length === 1 ? "Typ" : "Typen"} · {total} Items
        </span>
        <span className="font-mono text-[10.5px] text-muted">9 × {rows}</span>
      </div>

      <div
        className="rounded-[6px] border border-[#0c0d10] bg-[#c6c6c6] p-[3px] shadow-[inset_0_2px_0_#ffffff,inset_0_-2px_0_#555555]"
        style={{ imageRendering: "pixelated" }}
      >
        <div
          className="grid gap-[2px] rounded-[3px] p-[2px]"
          style={{
            gridTemplateColumns: "repeat(9, minmax(0, 1fr))",
            background: "#8b8b8b",
            boxShadow: "inset 2px 2px 0 #373737, inset -2px -2px 0 #ffffff",
          }}
        >
          {Array.from({ length: slotCount }, (_, index) => {
            const entry = entries[index];
            if (!entry) {
              return (
                <div
                  key={`empty-${index}`}
                  className="aspect-square rounded-[1px]"
                  style={{
                    background: "#8b8b8b",
                    boxShadow: "inset 2px 2px 0 #373737, inset -2px -2px 0 #ffffff",
                  }}
                />
              );
            }
            const [id, count] = entry;
            const label = pretty(id);
            return (
              <div
                key={id}
                title={`${label} (${id}) × ${count}`}
                aria-label={`${label} × ${count}`}
                data-testid={`inv-slot-${id}`}
                className="group relative flex aspect-square items-center justify-center rounded-[1px]"
                style={{
                  background: "#8b8b8b",
                  boxShadow: "inset 2px 2px 0 #373737, inset -2px -2px 0 #ffffff",
                }}
              >
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img
                  src={`/api/mc-icon/${encodeURIComponent(id)}`}
                  alt=""
                  draggable={false}
                  width={32}
                  height={32}
                  className="pointer-events-none h-[78%] w-[78%] select-none object-contain drop-shadow-[2px_2px_0_rgba(0,0,0,0.35)]"
                  style={{ imageRendering: "pixelated" }}
                  onError={(event) => {
                    event.currentTarget.style.display = "none";
                  }}
                />
                {count > 1 ? (
                  <span
                    className="pointer-events-none absolute bottom-[1px] right-[3px] font-mono text-[11px] font-bold leading-none text-white"
                    style={{ textShadow: "1px 1px 0 #3e3e3e, -1px 0 0 #3e3e3e, 0 1px 3px rgba(0,0,0,0.85)" }}
                  >
                    {count}
                  </span>
                ) : null}
              </div>
            );
          })}
        </div>
      </div>

      {entries.length === 0 ? <p className="text-[12px] text-muted">Inventar ist leer.</p> : null}
    </div>
  );
}
