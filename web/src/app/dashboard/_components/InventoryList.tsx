"use client";

import { Card, CardBody, CardHead } from "@/components/ui/card";

/** WEB-3 3c: dense `item → count` list, `minecraft:` dropped, highest count first. */
export function InventoryList({ inventory }: { inventory?: Record<string, number> }) {
  const rows = Object.entries(inventory ?? {})
    .filter(([, count]) => count > 0)
    .sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]));

  return (
    <Card>
      <CardHead title="Im Inventar" hint={`${rows.length} Positionen`} />
      <CardBody className="max-h-[260px] overflow-y-auto">
        {rows.length === 0 ? (
          <p className="py-4 text-center text-[12px] text-muted">Nichts dabei — oder kein Bot gespawnt.</p>
        ) : (
          <ul className="grid grid-cols-1 gap-x-4 sm:grid-cols-2">
            {rows.map(([id, count]) => (
              <li
                key={id}
                data-testid="inventory-row"
                className="flex items-baseline justify-between gap-2 border-b border-line py-1.5 last:border-b-0"
              >
                <span className="mono truncate text-[11.5px]">{id.replace("minecraft:", "")}</span>
                <span className="mono text-[11.5px] tabular-nums text-muted">{count}</span>
              </li>
            ))}
          </ul>
        )}
      </CardBody>
    </Card>
  );
}
