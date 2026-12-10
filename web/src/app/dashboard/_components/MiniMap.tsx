"use client";

import { Card, CardBody, CardHead } from "@/components/ui/card";

/**
 * WEB-3 3c: top-down map of the trail. x right, z down (south), like the game's
 * own map. No terrain in the MVP — the grid lines are chunk borders (16 blocks)
 * and the cross marks the last `move_to` target.
 */
export function MiniMap({
  trail,
  pos,
  target,
  offline = false,
}: {
  trail: Array<[number, number, number]> | undefined;
  pos?: [number, number, number] | null;
  target?: [number, number] | null;
  /** AC7: without a live position the trail is history, and the card says so. */
  offline?: boolean;
}) {
  const points = (trail ?? []).map(([x, , z]) => [x, z] as [number, number]);
  const all = [...points, ...(pos ? [[pos[0], pos[2]] as [number, number]] : []), ...(target ? [target] : [])];

  if (all.length === 0) {
    return (
      <Card>
        <CardHead title="Karte" hint="keine Position" />
        <CardBody>
          <p className="py-6 text-center text-[12px] text-muted">Sobald ein Bot läuft, zeichnet sich hier seine Spur.</p>
        </CardBody>
      </Card>
    );
  }

  const xs = all.map(([x]) => x);
  const zs = all.map(([, z]) => z);
  const minX = Math.min(...xs) - 8;
  const maxX = Math.max(...xs) + 8;
  const minZ = Math.min(...zs) - 8;
  const maxZ = Math.max(...zs) + 8;
  const width = Math.max(32, maxX - minX);
  const height = Math.max(32, maxZ - minZ);
  const size = Math.max(width, height);
  const padX = (size - width) / 2;
  const padZ = (size - height) / 2;

  const gridX: number[] = [];
  for (let x = Math.floor(minX / 16) * 16; x <= maxX; x += 16) gridX.push(x);
  const gridZ: number[] = [];
  for (let z = Math.floor(minZ / 16) * 16; z <= maxZ; z += 16) gridZ.push(z);

  return (
    <Card>
      <CardHead
        title="Karte"
        hint={
          offline
            ? `${points.length} Punkte · offline, Spur von zuletzt`
            : `${points.length} Punkte · ${Math.round(size)} × ${Math.round(size)} Blöcke`
        }
      />
      <CardBody className="p-2">
        <svg
          className="h-auto w-full"
          viewBox={`${minX - padX} ${minZ - padZ} ${size} ${size}`}
          role="img"
          aria-label="Spur des Bots von oben"
        >
          <defs>
            <clipPath id="map-clip">
              <rect x={minX - padX} y={minZ - padZ} width={size} height={size} />
            </clipPath>
          </defs>
          <g clipPath="url(#map-clip)" stroke="var(--line)" strokeWidth={0.4}>
            {gridX.map((x) => (
              <line key={`x${x}`} x1={x} y1={minZ - padZ} x2={x} y2={minZ - padZ + size} />
            ))}
            {gridZ.map((z) => (
              <line key={`z${z}`} x1={minX - padX} y1={z} x2={minX - padX + size} y2={z} />
            ))}
          </g>
          <polyline
            data-testid="map-trail"
            points={points.map(([x, z]) => `${x},${z}`).join(" ")}
            fill="none"
            stroke="var(--accent)"
            strokeWidth={0.6}
            opacity={offline ? 0.45 : 1}
            strokeLinejoin="round"
          />
          {target ? (
            <g stroke="var(--muted-fg)" strokeWidth={0.5}>
              <line x1={target[0] - 2} y1={target[1]} x2={target[0] + 2} y2={target[1]} />
              <line x1={target[0]} y1={target[1] - 2} x2={target[0]} y2={target[1] + 2} />
            </g>
          ) : null}
          {pos ? (
            <rect x={pos[0] - 1.2} y={pos[2] - 1.2} width={2.4} height={2.4} fill="var(--accent)" data-testid="map-bot" />
          ) : null}
        </svg>
      </CardBody>
    </Card>
  );
}
