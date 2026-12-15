"use client";

/**
 * Live-Weltkarte: eine Zelle pro Block, von oben. Die Daten kommen aus den
 * geladenen Chunks des Clients (`/api/map`), nicht aus RCON — deshalb ist ein
 * 64×64-Fenster in Millisekunden da und die Karte kann im Sekundentakt stehen.
 *
 * Lesart: Farbe = oberster Block, Helligkeit = Höhenunterschied zum Nordwesten
 * (Relief), Pfeil = Bot mit Blickrichtung. Das Blätterdach liegt standardmäßig
 * flach, sonst sieht man nur Wald und das Haus darunter nicht.
 */

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { ChevronLeft, ChevronRight, Crosshair, RefreshCw, Trees } from "lucide-react";

type MapData = {
  ok: boolean;
  detail?: string;
  error?: string;
  x0: number;
  z0: number;
  w: number;
  h: number;
  palette: string[];
  grid: number[][];
  y: number[][];
  player: { x: number; y: number; z: number; yaw: number };
  dimension: string;
  /** Hex-Farbe je Palette-Eintrag, vom Server aus den Block-Texturen gemittelt. */
  colors?: (string | null)[];
};

const COLORS: Record<string, string> = {
  "minecraft:water": "#2f6f9e",
  "minecraft:grass_block": "#5c9a4a",
  "minecraft:short_grass": "#6aa855",
  "minecraft:dirt": "#8a6b4a",
  "minecraft:coarse_dirt": "#7d6244",
  "minecraft:rooted_dirt": "#8b6f4f",
  "minecraft:podzol": "#6b4a2a",
  "minecraft:farmland": "#6b4f2a",
  "minecraft:wheat": "#c9a227",
  "minecraft:sand": "#d9cf9a",
  "minecraft:gravel": "#8d8783",
  "minecraft:stone": "#8c8c8c",
  "minecraft:cobblestone": "#767676",
  "minecraft:andesite": "#828282",
  "minecraft:diorite": "#c8c8c8",
  "minecraft:jungle_planks": "#9a6b3f",
  "minecraft:oak_planks": "#b08a52",
  "minecraft:spruce_planks": "#7d5c37",
  "minecraft:jungle_log": "#5b4327",
  "minecraft:oak_log": "#6b5334",
  "minecraft:jungle_leaves": "#3f7a35",
  "minecraft:oak_leaves": "#46803a",
  "minecraft:vine": "#4d7a3a",
  "minecraft:crafting_table": "#a3703f",
  "minecraft:furnace": "#6e6e6e",
  "minecraft:torch": "#d8a13a",
  "minecraft:jungle_door": "#96652f",
  "minecraft:obsidian": "#191325",
  "minecraft:lava": "#d2521f",
  "minecraft:snow": "#e8eef2",
  "minecraft:coal_ore": "#4a4a4a",
  "minecraft:iron_ore": "#b7a58c",
  "minecraft:chest": "#8a6a3a",
};

function rgbFromHex(hex: string): [number, number, number] {
  const n = parseInt(hex.slice(1), 16);
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
}

function colorFor(id: string | undefined, hex?: string | null): [number, number, number] {
  if (hex && /^#[0-9a-f]{6}$/i.test(hex)) return rgbFromHex(hex);
  if (!id) return [24, 26, 30];
  const known = COLORS[id];
  if (known) return rgbFromHex(known);
  // Unbekannter Block ohne Textur: ruhiges Neutral statt Regenbogen-Farben.
  return [112, 114, 118];
}

const SPANS = [32, 64, 96, 128];

export function WorldMap({ compact = false }: { compact?: boolean }) {
  const [span, setSpan] = useState(64);
  const [follow, setFollow] = useState(true);
  const [canopy, setCanopy] = useState(false);
  const [data, setData] = useState<MapData | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [hover, setHover] = useState<{ x: number; z: number; y: number; block: string } | null>(null);
  const [updated, setUpdated] = useState<string>("—");
  const center = useRef<{ x: number; z: number } | null>(null);
  const canvas = useRef<HTMLCanvasElement | null>(null);
  const buffer = useRef<HTMLCanvasElement | null>(null);

  const load = useCallback(async () => {
    const size = span;
    const params = new URLSearchParams({ w: String(size), h: String(size) });
    if (!follow && center.current) {
      params.set("x0", String(center.current.x - size / 2));
      params.set("z0", String(center.current.z - size / 2));
    }
    if (canopy) params.set("canopy", "1");
    try {
      const response = await fetch(`/api/map?${params.toString()}`, { cache: "no-store" });
      if (response.status === 401 || response.status === 403) {
        setError("Nicht angemeldet — bitte über die Konsole anmelden.");
        return;
      }
      const body = (await response.json()) as MapData;
      if (!body.ok) {
        setError(body.detail ?? body.error ?? "Karte nicht verfügbar");
        return;
      }
      setError(null);
      setData(body);
      if (follow) center.current = { x: Math.round(body.player.x), z: Math.round(body.player.z) };
      setUpdated(new Date().toLocaleTimeString("de-DE", { hour12: false }));
    } catch {
      setError("Client antwortet nicht");
    }
  }, [span, follow, canopy]);

  useEffect(() => {
    void load();
    const timer = setInterval(() => void load(), 5000);
    return () => clearInterval(timer);
  }, [load]);

  // Zeichnen: erst ein Pixel je Zelle in den Puffer, dann skaliert auf die Leinwand.
  useEffect(() => {
    const target = canvas.current;
    if (!target || !data) return;
    const { w, h, grid, y, palette } = data;
    if (!buffer.current) buffer.current = document.createElement("canvas");
    const off = buffer.current;
    off.width = w;
    off.height = h;
    const ctx = off.getContext("2d");
    if (!ctx) return;
    const image = ctx.createImageData(w, h);
    for (let z = 0; z < h; z += 1) {
      for (let x = 0; x < w; x += 1) {
        const idx = grid[z][x];
        const [r, g, b] = colorFor(idx >= 0 ? palette[idx] : undefined, idx >= 0 ? data.colors?.[idx] ?? null : null);
        // Relief: Höhe minus Höhe des Nordwest-Nachbarn, gedämpft.
        const here = y[z][x];
        const northWest = x > 0 && z > 0 ? y[z - 1][x - 1] : here;
        const slope = here < 0 || northWest < 0 ? 0 : Math.max(-1, Math.min(1, (here - northWest) / 4));
        const shade = 1 + slope * 0.45;
        const offset = (z * w + x) * 4;
        image.data[offset] = Math.max(0, Math.min(255, r * shade));
        image.data[offset + 1] = Math.max(0, Math.min(255, g * shade));
        image.data[offset + 2] = Math.max(0, Math.min(255, b * shade));
        image.data[offset + 3] = idx < 0 ? 90 : 255; // ungeladene Zelle bleibt blass
      }
    }
    ctx.putImageData(image, 0, 0);

    const ratio = window.devicePixelRatio || 1;
    const css = target.clientWidth || 640;
    target.width = Math.round(css * ratio);
    target.height = Math.round(css * ratio);
    const front = target.getContext("2d");
    if (!front) return;
    front.setTransform(ratio, 0, 0, ratio, 0, 0);
    front.imageSmoothingEnabled = false;
    front.clearRect(0, 0, css, css);
    front.drawImage(off, 0, 0, css, css);

    // Raster alle 16 Blöcke, damit man Abstände ablesen kann.
    const cell = css / w;
    front.strokeStyle = "rgba(255,255,255,0.08)";
    front.lineWidth = 1;
    for (let gx = 0; gx <= w; gx += 16) {
      front.beginPath();
      front.moveTo(gx * cell + 0.5, 0);
      front.lineTo(gx * cell + 0.5, css);
      front.stroke();
    }
    for (let gz = 0; gz <= h; gz += 16) {
      front.beginPath();
      front.moveTo(0, gz * cell + 0.5);
      front.lineTo(css, gz * cell + 0.5);
      front.stroke();
    }

    // Bot: Punkt + Blickrichtung (Minecraft-Yaw: 0 = Süd/+z, 90 = West/−x).
    const px = (data.player.x - data.x0) * cell;
    const pz = (data.player.z - data.z0) * cell;
    if (px > -20 && pz > -20 && px < css + 20 && pz < css + 20) {
      const yaw = (data.player.yaw * Math.PI) / 180;
      const dx = -Math.sin(yaw);
      const dz = Math.cos(yaw);
      front.save();
      front.translate(px, pz);
      front.fillStyle = "#4f8ef7";
      front.strokeStyle = "rgba(10,12,16,0.85)";
      front.lineWidth = 2;
      front.beginPath();
      front.moveTo(dx * 11, dz * 11);
      front.lineTo(-dz * 6 - dx * 4, dx * 6 - dz * 4);
      front.lineTo(dz * 6 - dx * 4, -dx * 6 - dz * 4);
      front.closePath();
      front.fill();
      front.stroke();
      front.restore();
    }
  }, [data]);

  const legend = useMemo(() => {
    if (!data) return [] as { id: string; count: number; color: string }[];
    const counts = new Map<string, number>();
    for (const row of data.grid) {
      for (const idx of row) {
        if (idx < 0) continue;
        const id = data.palette[idx];
        counts.set(id, (counts.get(id) ?? 0) + 1);
      }
    }
    const hexById = new Map<string, string>();
    data.palette.forEach((id, index) => {
      const hex = data.colors?.[index];
      if (hex && !hexById.has(id)) hexById.set(id, hex);
    });
    return [...counts.entries()]
      .sort((a, b) => b[1] - a[1])
      .slice(0, 8)
      .map(([id, count]) => ({
        id,
        count,
        color: hexById.get(id) ?? COLORS[id] ?? "#707276",
      }));
  }, [data]);

  const onMove = (event: React.MouseEvent<HTMLCanvasElement>) => {
    if (!data || !canvas.current) return;
    const box = canvas.current.getBoundingClientRect();
    const cell = box.width / data.w;
    const x = Math.floor((event.clientX - box.left) / cell);
    const z = Math.floor((event.clientY - box.top) / cell);
    if (x < 0 || z < 0 || x >= data.w || z >= data.h) {
      setHover(null);
      return;
    }
    const idx = data.grid[z][x];
    setHover({
      x: data.x0 + x,
      z: data.z0 + z,
      y: data.y[z][x],
      block: idx >= 0 ? data.palette[idx].replace("minecraft:", "") : "nicht geladen",
    });
  };

  const onClick = (event: React.MouseEvent<HTMLCanvasElement>) => {
    if (!data || !canvas.current) return;
    const box = canvas.current.getBoundingClientRect();
    const cell = box.width / data.w;
    const x = Math.floor((event.clientX - box.left) / cell);
    const z = Math.floor((event.clientY - box.top) / cell);
    center.current = { x: data.x0 + x, z: data.z0 + z };
    setFollow(false);
  };

  const shift = (delta: number) => {
    if (!data) return;
    const step = Math.round(span / 2) * delta;
    center.current = {
      x: (center.current?.x ?? Math.round(data.player.x)) + step,
      z: center.current?.z ?? Math.round(data.player.z),
    };
    setFollow(false);
  };

  const moveZ = (delta: number) => {
    if (!data) return;
    const step = Math.round(span / 2) * delta;
    center.current = {
      x: center.current?.x ?? Math.round(data.player.x),
      z: (center.current?.z ?? Math.round(data.player.z)) + step,
    };
    setFollow(false);
  };

  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-wrap items-center gap-2">
        <button
          type="button"
          onClick={() => setFollow((value) => !value)}
          className={`inline-flex items-center gap-1.5 rounded-md border px-2.5 py-1.5 text-[12.5px] ${
            follow
              ? "border-chip-accent-line bg-chip-accent-bg text-accent"
              : "border-line bg-surface-2 text-fg hover:border-line-strong"
          }`}
        >
          <Crosshair size={14} /> Bot folgen
        </button>
        <button
          type="button"
          onClick={() => setCanopy((value) => !value)}
          className={`inline-flex items-center gap-1.5 rounded-md border px-2.5 py-1.5 text-[12.5px] ${
            canopy
              ? "border-chip-accent-line bg-chip-accent-bg text-accent"
              : "border-line bg-surface-2 text-fg hover:border-line-strong"
          }`}
        >
          <Trees size={14} /> Blätterdach
        </button>
        <div className="inline-flex items-center gap-1 rounded-md border border-line bg-surface-2 px-1 py-1">
          <button
            type="button"
            aria-label="Kleinerer Ausschnitt"
            onClick={() => setSpan((value) => SPANS[Math.max(0, SPANS.indexOf(value) - 1)])}
            className="rounded p-1 text-muted hover:text-fg disabled:opacity-40"
            disabled={span === SPANS[0]}
          >
            <ChevronLeft size={14} />
          </button>
          <span className="min-w-[74px] text-center font-mono text-[12px] text-muted">
            {span}×{span}
          </span>
          <button
            type="button"
            aria-label="Größerer Ausschnitt"
            onClick={() => setSpan((value) => SPANS[Math.min(SPANS.length - 1, SPANS.indexOf(value) + 1)])}
            className="rounded p-1 text-muted hover:text-fg disabled:opacity-40"
            disabled={span === SPANS[SPANS.length - 1]}
          >
            <ChevronRight size={14} />
          </button>
        </div>
        <div className="inline-flex items-center gap-1 rounded-md border border-line bg-surface-2 p-1">
          <button type="button" aria-label="West" onClick={() => shift(-1)} className="rounded px-1.5 py-1 text-[12px] text-muted hover:text-fg">
            W
          </button>
          <button type="button" aria-label="Ost" onClick={() => shift(1)} className="rounded px-1.5 py-1 text-[12px] text-muted hover:text-fg">
            O
          </button>
          <button type="button" aria-label="Nord" onClick={() => moveZ(-1)} className="rounded px-1.5 py-1 text-[12px] text-muted hover:text-fg">
            N
          </button>
          <button type="button" aria-label="Süd" onClick={() => moveZ(1)} className="rounded px-1.5 py-1 text-[12px] text-muted hover:text-fg">
            S
          </button>
        </div>
        <button
          type="button"
          onClick={() => void load()}
          className="inline-flex items-center gap-1.5 rounded-md border border-line bg-surface-2 px-2.5 py-1.5 text-[12.5px] text-fg hover:border-line-strong"
        >
          <RefreshCw size={14} /> Neu
        </button>
        <span className="ml-auto font-mono text-[11.5px] text-muted">Stand {updated}</span>
      </div>

      <div className={compact ? "grid gap-4" : "grid gap-4 lg:grid-cols-[minmax(0,1fr)_240px]"}>
        
        <div className="relative overflow-hidden rounded-lg border border-line bg-surface">
          <canvas
            ref={canvas}
            onMouseMove={onMove}
            onMouseLeave={() => setHover(null)}
            onClick={onClick}
            className="block aspect-square w-full cursor-crosshair"
          />
          {error ? (
            <div className="absolute inset-0 flex items-center justify-center bg-bg/85 p-6 text-center">
              <div>
                <p className="text-[13px] font-medium text-fg">Keine Karte</p>
                <p className="mt-1 text-[12.5px] text-muted">{error}</p>
              </div>
            </div>
          ) : null}
          {hover && !error ? (
            <div className="pointer-events-none absolute left-2 top-2 rounded-md border border-line bg-bg/90 px-2 py-1 font-mono text-[11.5px] text-fg">
              {hover.x} / {hover.y} / {hover.z} · {hover.block}
            </div>
          ) : null}
        </div>

        {compact ? null : (
        <div className="flex flex-col gap-3">
          <div className="rounded-lg border border-line bg-surface p-3">
            <p className="text-[11px] font-medium uppercase tracking-wide text-muted">Bot</p>
            {data ? (
              <p className="mt-1 font-mono text-[12.5px] leading-relaxed text-fg">
                {data.player.x.toFixed(1)} / {data.player.y.toFixed(1)} / {data.player.z.toFixed(1)}
                <br />
                <span className="text-muted">{data.dimension.replace("minecraft:", "")}</span>
              </p>
            ) : (
              <p className="mt-1 text-[12.5px] text-muted">—</p>
            )}
          </div>

          <div className="rounded-lg border border-line bg-surface p-3">
            <p className="text-[11px] font-medium uppercase tracking-wide text-muted">Was hier steht</p>
            <ul className="mt-2 flex flex-col gap-1.5">
              {legend.map((entry) => (
                <li key={entry.id} className="flex items-center gap-2 text-[12px] text-fg">
                  <span
                    className="inline-block size-3 rounded-sm border border-black/20"
                    style={{ background: entry.color }}
                  />
                  <span className="truncate">{entry.id.replace("minecraft:", "")}</span>
                  <span className="ml-auto font-mono text-[11px] text-muted">{entry.count}</span>
                </li>
              ))}
              {legend.length === 0 ? <li className="text-[12px] text-muted">—</li> : null}
            </ul>
          </div>

          <p className="text-[11.5px] leading-relaxed text-muted">
            Klick setzt den Mittelpunkt, Ziehen ist nicht nötig. Die Karte zeigt nur geladene
            Chunks — blasse Zellen sind noch nicht geladen.
          </p>
        </div>
        )}
      </div>
    </div>
  );
}
