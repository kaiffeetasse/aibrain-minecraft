"use client";

/**
 * Minecraft-Inventar wie im Spiel: Rüstung (Helm, Brust, Hose, Stiefel),
 * Rucksack (3×9) und Hotbar (9 Slots, aktiver Slot hervorgehoben) plus
 * Schildhand. Die Client-API liefert die echten Slots (0..8 Hotbar, 9..35
 * Rucksack, 36..39 Rüstung Stiefel→Helm, 40 Schildhand) und die Item-Mengen.
 * Icons kommen aus `/api/mc-icon/<id>` (PrismarineJS/minecraft-assets).
 */

export type InventorySlot = { id: string; count: number } | null;

export type InventoryData = {
  items: Record<string, number>;
  slots: InventorySlot[];
  selected: number;
};

const SLOT_BG = "#8b8b8b";
const SLOT_SHADOW = "inset 2px 2px 0 #373737, inset -2px -2px 0 #ffffff";
const GRID_SHADOW = "inset 2px 2px 0 #373737, inset -2px -2px 0 #ffffff";

function pretty(id: string): string {
  return id
    .split("_")
    .map((word) => (word ? word[0].toUpperCase() + word.slice(1) : word))
    .join(" ");
}

function Slot({
  slot,
  selected = false,
  label,
  testId,
}: {
  slot: InventorySlot;
  selected?: boolean;
  label?: string;
  testId?: string;
}) {
  const text = slot ? `${pretty(slot.id)} (${slot.id}) × ${slot.count}` : (label ?? "leer");
  return (
    <div
      title={text}
      aria-label={text}
      data-testid={testId}
      data-item={slot?.id ?? undefined}
      data-selected={selected ? "true" : undefined}
      className="relative flex aspect-square items-center justify-center rounded-[1px]"
      style={{
        background: selected ? "#a6a6a6" : SLOT_BG,
        boxShadow: selected ? `0 0 0 2px #ffffff, ${SLOT_SHADOW}` : SLOT_SHADOW,
        zIndex: selected ? 1 : undefined,
      }}
    >
      {slot ? (
        <>
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img
            src={`/api/mc-icon/${encodeURIComponent(slot.id)}`}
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
          {slot.count > 1 ? (
            <span
              className="pointer-events-none absolute bottom-[1px] right-[3px] font-mono text-[11px] font-bold leading-none text-white"
              style={{ textShadow: "1px 1px 0 #3e3e3e, -1px 0 0 #3e3e3e, 0 1px 3px rgba(0,0,0,0.85)" }}
            >
              {slot.count}
            </span>
          ) : null}
        </>
      ) : null}
    </div>
  );
}

function SlotGrid({ children }: { children: React.ReactNode }) {
  return (
    <div
      className="grid gap-[2px] rounded-[3px] p-[2px]"
      style={{
        gridTemplateColumns: "repeat(9, minmax(0, 1fr))",
        background: SLOT_BG,
        boxShadow: GRID_SHADOW,
      }}
    >
      {children}
    </div>
  );
}

function Caption({ children }: { children: React.ReactNode }) {
  return <span className="text-[10px] font-semibold uppercase tracking-[0.06em] text-[#3f3f3f]">{children}</span>;
}

function legacySlots(items: Record<string, number>): InventorySlot[] {
  const entries = Object.entries(items)
    .filter(([, count]) => count > 0)
    .sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]));
  const slots: InventorySlot[] = Array.from({ length: 41 }, () => null);
  entries.slice(0, 27).forEach(([id, count], index) => {
    slots[9 + index] = { id, count };
  });
  return slots;
}

export function McInventory({ inventory }: { inventory: InventoryData | null }) {
  const rawSlots = inventory?.slots ?? [];
  const hasSlots = rawSlots.length > 0;
  const slots = hasSlots ? rawSlots : legacySlots(inventory?.items ?? {});
  const selected = inventory?.selected ?? 0;
  const at = (index: number): InventorySlot => slots[index] ?? null;

  const hotbar = Array.from({ length: 9 }, (_, index) => at(index));
  const main = Array.from({ length: 27 }, (_, index) => at(9 + index));
  // Vanilla: 36 Stiefel, 37 Hose, 38 Brust, 39 Helm → Anzeige Helm zuerst.
  const armor = [at(39), at(38), at(37), at(36)];
  const armorLabels = ["Helm", "Brust", "Hose", "Stiefel"];
  const offhand = at(40);

  const entries = Object.entries(inventory?.items ?? {}).filter(([, count]) => count > 0);
  const total = entries.reduce((sum, [, count]) => sum + count, 0);
  const hotbarUsed = hotbar.filter(Boolean).length;
  const armorUsed = armor.filter(Boolean).length;

  return (
    <div className="flex flex-col gap-2.5">
      <div className="flex flex-wrap items-baseline justify-between gap-x-3 gap-y-0.5 text-[11.5px] text-muted">
        <span>
          {entries.length} {entries.length === 1 ? "Typ" : "Typen"} · {total} Items
        </span>
        <span className="font-mono text-[10.5px] text-muted">
          Hotbar {hotbarUsed}/9 · Rüstung {armorUsed}/4
        </span>
      </div>

      <div
        className="flex flex-col gap-2 rounded-[6px] border border-[#0c0d10] bg-[#c6c6c6] p-[5px] shadow-[inset_0_2px_0_#ffffff,inset_0_-2px_0_#555555]"
        style={{ imageRendering: "pixelated" }}
      >
        <div className="flex flex-col gap-1">
          <Caption>Rüstung</Caption>
          <SlotGrid>
            {armor.map((slot, index) => (
              <Slot key={`armor-${index}`} slot={slot} label={armorLabels[index]} testId={`inv-armor-${index}`} />
            ))}
            {Array.from({ length: 5 }, (_, index) => (
              <div key={`armor-spacer-${index}`} aria-hidden />
            ))}
          </SlotGrid>
        </div>

        <div className="flex flex-col gap-1">
          <Caption>Rucksack</Caption>
          <SlotGrid>
            {main.map((slot, index) => (
              <Slot key={`main-${index}`} slot={slot} label={`Rucksack ${index + 1} (leer)`} testId={`inv-main-${index}`} />
            ))}
          </SlotGrid>
        </div>

        <div className="flex flex-col gap-1">
          <Caption>Hotbar</Caption>
          <div className="flex items-start gap-1.5">
            <div className="min-w-0 flex-1">
              <SlotGrid>
                {hotbar.map((slot, index) => (
                  <Slot
                    key={`hotbar-${index}`}
                    slot={slot}
                    selected={index === selected}
                    label={`Hotbar ${index + 1} (leer)`}
                    testId={`inv-hotbar-${index}`}
                  />
                ))}
              </SlotGrid>
            </div>
            <div className="flex w-[10.5%] flex-none flex-col items-center gap-0.5">
              <span className="text-[9px] leading-none text-[#3f3f3f]">Schild</span>
              <div className="w-full">
                <Slot slot={offhand} label="Schildhand (leer)" testId="inv-offhand" />
              </div>
            </div>
          </div>
        </div>
      </div>

      {entries.length === 0 ? <p className="text-[12px] text-muted">Inventar ist leer.</p> : null}
      {hasSlots ? null : (
        <p className="text-[11px] text-muted">Der Client liefert noch keine Slots — Anzeige nach Mengen sortiert.</p>
      )}
    </div>
  );
}
