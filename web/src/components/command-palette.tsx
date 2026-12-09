"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { CornerDownLeft, MoonStar, Play, Square, Search, Terminal } from "lucide-react";

import { toggleTheme } from "@/components/theme-toggle";
import { cn } from "@/lib/cn";
import { filterItems, moveCursor, type PaletteItem } from "@/lib/palette";

/**
 * WEB-7 AC4: one palette for navigation and the two actions an operator needs
 * fastest. Ctrl/Cmd+K opens it, Escape closes, arrows move, Enter runs.
 * Deliberately dependency-free: cmdk would add ~10 kB for behaviour this file
 * already covers in 120 lines (see docs/research/web7-palette-and-charts.md).
 */
const ITEMS: PaletteItem[] = [
  { id: "/dashboard", label: "Zu Übersicht", hint: "Status, Aufgabe, Verlauf", keywords: ["dashboard", "status", "startseite"], group: "Gehe zu" },
  { id: "/runs", label: "Zu Läufen", hint: "Labor, Erfolgsquote, Kosten", keywords: ["läufe", "runs", "labor", "kosten", "bench"], group: "Gehe zu" },
  { id: "/connect", label: "Zu Konsole", hint: "Erweiterte Steuerung, Rollen, Guard", keywords: ["konsole", "connect", "rollen", "guard"], group: "Gehe zu" },
  { id: "/sessions", label: "Zu Sessions", hint: "Eigener Server, Bot joint", keywords: ["sessions", "server", "join"], group: "Gehe zu" },
  { id: "spawn", label: "Bot spawnen", hint: "aibrain spawn", keywords: ["spawn", "start", "spieler"], group: "Aktion" },
  { id: "stop", label: "Agent stoppen", hint: "aibrain stop", keywords: ["stop", "stopp", "abbrechen", "panik"], group: "Aktion" },
  { id: "theme", label: "Design wechseln", hint: "Hell / Dunkel", keywords: ["theme", "dark", "hell", "dunkel"], group: "Aktion" },
];

type Props = { open: boolean; onClose: () => void };

/** Mounted only while open, so every opening starts from a clean query state. */
export function CommandPalette({ open, onClose }: Props) {
  return open ? <PaletteDialog onClose={onClose} /> : null;
}

function PaletteDialog({ onClose }: { onClose: () => void }) {
  const router = useRouter();
  const [query, setQuery] = useState("");
  const [cursor, setCursor] = useState(0);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  const results = useMemo(() => filterItems(ITEMS, query), [query]);

  useEffect(() => {
    const frame = requestAnimationFrame(() => inputRef.current?.focus());
    return () => cancelAnimationFrame(frame);
  }, []);

  const run = useCallback(
    async (item: PaletteItem) => {
      if (item.id.startsWith("/")) {
        onClose();
        router.push(item.id);
        return;
      }
      if (item.id === "theme") {
        toggleTheme();
        onClose();
        return;
      }
      const token = window.sessionStorage.getItem("aibrain_token") ?? "";
      setBusy(true);
      setNotice(null);
      try {
        const response = await fetch("/api/command", {
          method: "POST",
          headers: { "content-type": "application/json", ...(token ? { "x-aibrain-token": token } : {}) },
          body: JSON.stringify({ command: item.id === "spawn" ? "aibrain spawn ConsoleBot" : "aibrain stop" }),
        });
        const answer = (await response.json().catch(() => ({ ok: false, error: `HTTP ${response.status}` }))) as {
          ok: boolean;
          error?: string;
        };
        if (!answer.ok) {
          setNotice(answer.error === "unauthorized" ? "Token fehlt — in der Konsole eintragen." : (answer.error ?? "Befehl fehlgeschlagen"));
          return;
        }
        onClose();
      } catch (error) {
        setNotice(error instanceof Error ? error.message : String(error));
      } finally {
        setBusy(false);
      }
    },
    [onClose, router],
  );

  return (
    <div
      className="fixed inset-0 z-50 flex items-start justify-center bg-[var(--overlay)] px-3 pt-[12vh]"
      role="dialog"
      aria-modal="true"
      aria-label="Befehlspalette"
      data-testid="command-palette"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget) onClose();
      }}
    >
      <div
        className="w-full max-w-[520px] overflow-hidden rounded-[10px] border border-line bg-surface shadow-[0_16px_48px_rgba(0,0,0,0.22)]"
        onKeyDown={(event) => {
          if (event.key === "Escape") {
            event.preventDefault();
            onClose();
          } else if (event.key === "ArrowDown") {
            event.preventDefault();
            setCursor((current) => moveCursor(current, 1, results.length));
          } else if (event.key === "ArrowUp") {
            event.preventDefault();
            setCursor((current) => moveCursor(current, -1, results.length));
          } else if (event.key === "Enter" && results[cursor]) {
            event.preventDefault();
            void run(results[cursor]);
          }
        }}
      >
        <div className="flex items-center gap-2 border-b border-line px-3">
          <Search size={15} strokeWidth={1.7} className="flex-none text-muted" />
          <input
            ref={inputRef}
            value={query}
            onChange={(event) => {
              setQuery(event.target.value);
              setCursor(0);
            }}
            placeholder="Springen oder ausführen…"
            aria-label="Befehl suchen"
            className="h-11 min-w-0 flex-1 bg-transparent text-[13.5px] outline-none placeholder:text-muted"
          />
          <kbd className="mono rounded-[5px] border border-line px-1.5 py-0.5 text-[10px] text-muted">Esc</kbd>
        </div>

        <ul className="max-h-[320px] overflow-y-auto py-1" role="listbox">
          {results.length === 0 ? (
            <li className="px-3 py-6 text-center text-[12px] text-muted">Kein Treffer für „{query}“.</li>
          ) : null}
          {results.map((item, index) => {
            const Icon = item.id === "spawn" ? Play : item.id === "stop" ? Square : item.id === "theme" ? MoonStar : Terminal;
            const active = index === cursor;
            return (
              <li key={item.id} role="option" aria-selected={active}>
                <button
                  type="button"
                  data-testid={`palette-${item.id.replace("/", "")}`}
                  onMouseEnter={() => setCursor(index)}
                  onClick={() => void run(item)}
                  disabled={busy}
                  className={cn(
                    "flex w-full items-center gap-2.5 px-3 py-2 text-left transition-colors disabled:opacity-50",
                    active ? "bg-surface-2" : "bg-transparent",
                  )}
                >
                  <span
                    className={cn(
                      "grid h-6 w-6 flex-none place-items-center rounded-[6px] border border-line",
                      active ? "text-accent" : "text-muted",
                    )}
                  >
                    <Icon size={13} strokeWidth={1.8} />
                  </span>
                  <span className="min-w-0 flex-1">
                    <span className="block truncate text-[12.5px] font-medium">{item.label}</span>
                    {item.hint ? <span className="block truncate text-[11px] text-muted">{item.hint}</span> : null}
                  </span>
                  {active ? <CornerDownLeft size={12} strokeWidth={1.7} className="flex-none text-muted" /> : null}
                </button>
              </li>
            );
          })}
        </ul>

        {notice ? <p className="border-t border-line px-3 py-2 text-[11.5px] text-danger">{notice}</p> : null}
        <div className="flex items-center justify-between border-t border-line px-3 py-1.5 text-[10.5px] text-muted">
          <span>↑↓ wählen · ↵ ausführen</span>
          <span className="mono">Ctrl/Cmd K</span>
        </div>
      </div>
    </div>
  );
}
