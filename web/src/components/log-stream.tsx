"use client";

/**
 * Live-Log der Konsole: alles, was der Agent tut, in einer Spalte.
 *
 * Ein Strom (`/api/logs`) führt drei Spuren zusammen — Agent (LLM-Anfragen,
 * Antworten, Tool-Aufrufe), Welt (Positionen, Sprünge, Reconnects) und RCON.
 * Damit ist im Browser nachvollziehbar, was gedacht, entschieden und getan wurde,
 * ohne dass jemand im Repo nachsieht.
 */

import { useEffect, useMemo, useRef, useState } from "react";
import { Pause, Play, Search, Trash2 } from "lucide-react";

type Kind = "agent" | "motion" | "rcon" | "tasklog" | string;

type Row = {
  id: number;
  at: string;
  kind: Kind;
  type: string;
  badge: string;
  text: string;
  detail?: string;
  raw: string;
  tone: string;
};

const TONES: Record<string, string> = {
  llm_request: "text-sky-300 border-sky-400/30 bg-sky-400/10",
  llm_response: "text-indigo-300 border-indigo-400/30 bg-indigo-400/10",
  reasoning: "text-violet-300 border-violet-400/30 bg-violet-400/10",
  tool_call: "text-emerald-300 border-emerald-400/30 bg-emerald-400/10",
  run_start: "text-amber-300 border-amber-400/30 bg-amber-400/10",
  run_end: "text-amber-300 border-amber-400/30 bg-amber-400/10",
  jump: "text-red-300 border-red-400/30 bg-red-400/10",
  lost: "text-orange-300 border-orange-400/30 bg-orange-400/10",
  back: "text-orange-300 border-orange-400/30 bg-orange-400/10",
  rcon: "text-yellow-300 border-yellow-400/30 bg-yellow-400/10",
  move: "text-muted border-line bg-surface-2",
  tasklog: "text-fg border-line bg-surface-2",
};

const FILTERS = [
  { id: "agent", label: "Agent" },
  { id: "llm", label: "LLM" },
  { id: "tool", label: "Tools" },
  { id: "motion", label: "Welt" },
  { id: "rcon", label: "RCON" },
  { id: "tasklog", label: "Ausgabe" },
];

function shorten(value: unknown, max = 220): string {
  const text = typeof value === "string" ? value : JSON.stringify(value);
  if (!text) return "";
  return text.length > max ? `${text.slice(0, max)}…` : text;
}

function summarise(kind: Kind, raw: string): Omit<Row, "id" | "raw"> {
  if (kind === "tasklog" || !raw.trim().startsWith("{")) {
    let at = new Date().toISOString().slice(11, 19);
    let text = raw.trim();
    if (kind === "tasklog") {
      const match = /^(\d{12,})\t(.*)$/.exec(text);
      if (match) {
        at = new Date(Number(match[1])).toISOString().slice(11, 19);
        text = match[2];
      }
    }
    return { at, kind, type: "log", badge: kind === "tasklog" ? "OUT" : kind, text, tone: TONES[kind] ?? TONES.tasklog };
  }
  let data: Record<string, unknown> = {};
  try {
    data = JSON.parse(raw) as Record<string, unknown>;
  } catch {
    return { at: "", kind, type: "raw", badge: kind, text: raw, tone: TONES.tasklog };
  }
  const at = typeof data.ts === "string" ? data.ts.slice(11, 23) : new Date().toISOString().slice(11, 23);
  const type = String(data.type ?? kind);

  if (type === "llm_request") {
    const messages = (data.messages as Array<{ role?: string; content?: string }> | undefined) ?? [];
    const last = messages[messages.length - 1];
    return {
      at, kind, type, badge: "LLM →", tone: TONES.llm_request,
      text: `${data.model ?? "?"} · ${messages.length} Nachrichten · ${Array.isArray(data.tools) ? data.tools.length : 0} Tools`,
      detail: last ? `${last.role}: ${shorten(last.content ?? "", 400)}` : undefined,
    };
  }
  if (type === "llm_response") {
    return {
      at, kind, type, badge: "LLM ←", tone: TONES.llm_response,
      text: data.tool_calls ? `will ${(data.tool_calls as Array<{ function?: { name?: string } }>).map((c) => c.function?.name).join(", ")}` : shorten(data.content ?? "(keine Antwort)", 400),
      detail: data.reasoning ? `Denken: ${shorten(data.reasoning, 500)}` : data.usage ? `Tokens: ${JSON.stringify(data.usage)} · ${data.duration_ms} ms` : undefined,
    };
  }
  if (type === "tool_call") {
    return {
      at, kind, type, badge: String(data.name ?? "tool"), tone: TONES.tool_call,
      text: shorten(data.args ?? {}, 200),
      detail: `${shorten(data.result ?? {}, 400)} · ${data.duration_ms ?? "?"} ms`,
    };
  }
  if (type === "run_start") {
    return { at, kind, type, badge: "START", tone: TONES.run_start, text: String(data.task ?? ""), detail: `Modell ${data.model ?? "?"}` };
  }
  if (type === "run_end") {
    return { at, kind, type, badge: data.ok ? "OK" : "FAIL", tone: TONES.run_end, text: String(data.detail ?? ""), detail: `${data.steps ?? "?"} Schritte` };
  }
  if (type === "jump") {
    return {
      at, kind, type, badge: "SPRUNG", tone: TONES.jump,
      text: `${data.delta} Blöcke · ${JSON.stringify(data.from)} → ${JSON.stringify(data.to)}`,
      detail: `${data.speed ?? "?"} Blöcke/s · ${data.detail ?? ""}`,
    };
  }
  if (type === "move") {
    return {
      at, kind, type, badge: "POS", tone: TONES.move,
      text: `${data.x}, ${data.y}, ${data.z} · yaw ${data.yaw} · Pfad ${data.path}`,
      detail: String(data.detail ?? ""),
    };
  }
  if (type === "lost" || type === "back" || type === "not_in_game") {
    return { at, kind, type, badge: type.toUpperCase(), tone: TONES[type] ?? TONES.move, text: shorten(data.detail ?? data.pos ?? "", 200), detail: data.away_s ? `${data.away_s}s weg` : undefined };
  }
  if (kind === "rcon") {
    return { at, kind, type: "rcon", badge: "RCON", tone: TONES.rcon, text: shorten(data.command ?? raw, 240) };
  }
  return { at, kind, type, badge: type, tone: TONES.move, text: shorten(data, 240) };
}

export function LogStream({ compact = false }: { compact?: boolean } = {}) {
  const [rows, setRows] = useState<Row[]>([]);
  const [paused, setPaused] = useState(false);
  const [follow, setFollow] = useState(true);
  const [query, setQuery] = useState("");
  const [active, setActive] = useState<string[]>(["agent", "llm", "tool", "motion", "rcon", "tasklog"]);
  const [status, setStatus] = useState<"connecting" | "live" | "closed">("connecting");
  const bottom = useRef<HTMLDivElement | null>(null);
  const counter = useRef(0);
  const pausedRows = useRef<Row[]>([]);
  const pausedRef = useRef(false);
  pausedRef.current = paused;

  useEffect(() => {
    const source = new EventSource("/api/logs");
    source.onopen = () => setStatus("live");
    source.onerror = () => setStatus("closed");
    source.onmessage = (event) => {
      try {
        const payload = JSON.parse(event.data) as { kind: Kind; line: string };
        const summary = summarise(payload.kind, payload.line);
        const row: Row = { ...summary, id: (counter.current += 1), raw: payload.line, kind: payload.kind };
        if (pausedRef.current) {
          pausedRows.current = [...pausedRows.current.slice(-400), row];
          return;
        }
        setRows((current) => [...current.slice(-799), row]);
      } catch {
        /* beschädigte Zeile überspringen */
      }
    };
    return () => source.close();
  }, []);

  useEffect(() => {
    if (follow && bottom.current) bottom.current.scrollIntoView({ block: "end" });
  }, [rows, follow]);

  const visible = useMemo(() => {
    const needle = query.trim().toLowerCase();
    return rows.filter((row) => {
      const group =
        row.type.startsWith("llm") ? "llm"
        : row.type === "tool_call" ? "tool"
        : row.kind === "motion" || row.type === "jump" ? "motion"
        : row.kind === "rcon" ? "rcon"
        : row.kind === "tasklog" ? "tasklog"
        : "agent";
      if (!active.includes(group)) return false;
      if (!needle) return true;
      return `${row.text} ${row.detail ?? ""} ${row.badge}`.toLowerCase().includes(needle);
    });
  }, [rows, active, query]);

  const toggle = (id: string) =>
    setActive((current) => (current.includes(id) ? current.filter((item) => item !== id) : [...current, id]));

  return (
    <div className="flex flex-col gap-3">
      <div className="flex flex-wrap items-center gap-2">
        {FILTERS.map((filter) => (
          <button
            key={filter.id}
            type="button"
            onClick={() => toggle(filter.id)}
            className={`rounded-md border px-2.5 py-1 text-[12px] ${
              active.includes(filter.id)
                ? "border-chip-accent-line bg-chip-accent-bg text-accent"
                : "border-line bg-surface-2 text-muted hover:text-fg"
            }`}
          >
            {filter.label}
          </button>
        ))}
        <div className="relative ml-1">
          <Search size={13} className="pointer-events-none absolute left-2 top-1/2 -translate-y-1/2 text-muted" />
          <input
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder="filtern…"
            className="h-7 w-40 rounded-md border border-line bg-surface-2 pl-7 pr-2 font-mono text-[12px] text-fg outline-none focus:border-line-strong"
          />
        </div>
        <button
          type="button"
          onClick={() => {
            setPaused((value) => {
              if (value) {
                setRows((current) => [...current, ...pausedRows.current].slice(-800));
                pausedRows.current = [];
              }
              return !value;
            });
          }}
          className="inline-flex items-center gap-1 rounded-md border border-line bg-surface-2 px-2 py-1 text-[12px] text-fg hover:border-line-strong"
        >
          {paused ? <Play size={12} /> : <Pause size={12} />} {paused ? "Weiter" : "Pause"}
        </button>
        <button
          type="button"
          onClick={() => setFollow((value) => !value)}
          className={`rounded-md border px-2 py-1 text-[12px] ${
            follow ? "border-chip-accent-line bg-chip-accent-bg text-accent" : "border-line bg-surface-2 text-muted"
          }`}
        >
          Auto-Scroll
        </button>
        <button
          type="button"
          onClick={() => setRows([])}
          className="inline-flex items-center gap-1 rounded-md border border-line bg-surface-2 px-2 py-1 text-[12px] text-muted hover:text-fg"
        >
          <Trash2 size={12} /> Leeren
        </button>
        <span className="ml-auto flex items-center gap-1.5 font-mono text-[11.5px] text-muted">
          <span className={`inline-block size-1.5 rounded-full ${status === "live" ? "bg-ok" : status === "connecting" ? "bg-warn" : "bg-danger"}`} />
          {status === "live" ? "live" : status === "connecting" ? "verbinde…" : "getrennt — ggf. anmelden"} · {visible.length} Zeilen
        </span>
      </div>

      <div className={`${compact ? "max-h-[360px]" : "max-h-[70vh]"} overflow-auto rounded-lg border border-line bg-[#0b0d11] p-2 font-mono text-[11.5px] leading-relaxed text-[#d4d8de]`}>
        {visible.length === 0 ? (
          <p className="px-2 py-6 text-center text-[12px] text-[#7c828c]">
            Noch nichts im Log. Sobald eine Aufgabe läuft oder der Bot sich bewegt, erscheint es hier.
          </p>
        ) : (
          visible.map((row) => (
            <div key={row.id} className="group flex gap-2 border-b border-white/5 px-1 py-0.5 last:border-0">
              <span className="shrink-0 text-[#6b7280]">{row.at}</span>
              <span className={`shrink-0 rounded border px-1 text-[10.5px] uppercase tracking-wide ${row.tone}`}>{row.badge}</span>
              <span className="min-w-0 flex-1 break-words">
                {row.text}
                {row.detail ? <span className="block text-[11px] text-[#8f95a0]">{row.detail}</span> : null}
              </span>
            </div>
          ))
        )}
        <div ref={bottom} />
      </div>

      {compact ? null : (
      <p className="text-[11.5px] text-muted">
        Quellen: <code>state/agent-*.jsonl</code> (LLM und Tools), <code>state/motion-*.jsonl</code> (Positionen),
        <code> state/rcon.jsonl</code> (Befehle) und die Ausgabe des Agenten. Denkwege erscheinen, wenn das Modell
        sie liefert (DeepSeek-Reasoner).
      </p>
      )}
    </div>
  );
}
