"use client";

import Link from "next/link";
import { describeError } from "@/lib/error-text";
import { useCallback, useEffect, useRef, useState } from "react";
import {
  Activity,
  ArrowLeft,
  Bot,
  CircleStop,
  Heart,
  KeyRound,
  MapPin,
  Play,
  Plus,
  RefreshCw,
  Terminal,
  Trash2,
  Utensils,
} from "lucide-react";

type Status = {
  online: boolean;
  error?: string;
  agentState: "idle" | "thinking" | "acting" | "busy" | "unknown";
  agentDetail: string;
  lastResult: string;
  bot: {
    name: string;
    pos: [number, number, number];
    health: number;
    food: number;
    dimension: string;
    mode: string;
    task: string;
  } | null;
  rcon: { host: string; port: number; configured: boolean };
};

type HistoryEntry = { at: string; command: string; ok: boolean; output: string };

const EMPTY: Status = {
  online: false,
  agentState: "unknown",
  agentDetail: "",
  lastResult: "",
  bot: null,
  rcon: { host: "127.0.0.1", port: 25575, configured: false },
};

const STATE_LABEL: Record<Status["agentState"], string> = {
  idle: "bereit",
  thinking: "denkt",
  acting: "handelt",
  busy: "beschäftigt",
  unknown: "unbekannt",
};

const SCENARIOS: { label: string; task: string }[] = [
  { label: "Holz → Schwert", task: "Chop 6 logs by hand, craft planks, a crafting table, sticks and a wooden sword. Report the counts." },
  { label: "Spitzhacke → Stein", task: "Craft a wooden pickaxe and mine 5 stone blocks into cobblestone. Report the cobblestone count." },
  { label: "Zombie jagen", task: "Find a hostile zombie or skeleton, kill it in melee and collect its drop." },
  { label: "Bogen bauen", task: "Kill spiders for 3 string, craft a bow with 3 sticks, and report your bow count." },
  { label: "Fackeln", task: "Mine coal ore with a pickaxe, craft 4 torches and place two of them." },
];

const EXAMPLES = [
  "Mine 8 oak logs near you and report the count",
  "Build a 3x3 plank platform at 20 -60 20 and verify it",
  "Craft a chest and place it at 22 -60 22",
];

export default function Dashboard() {
  const [status, setStatus] = useState<Status>(EMPTY);
  const [task, setTask] = useState("");
  const [history, setHistory] = useState<HistoryEntry[]>([]);
  const [token, setToken] = useState("");
  const [busy, setBusy] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [updatedAt, setUpdatedAt] = useState<number | null>(null);
  const [now, setNow] = useState<number | null>(null);
  const timer = useRef<ReturnType<typeof setInterval> | null>(null);

  useEffect(() => {
    // One-time, hydration-safe read of browser storage. Deriving it in a state
    // initializer would mismatch the server render, so the effect is correct
    // here even though the rule prefers otherwise.
    const savedToken = window.sessionStorage.getItem("aibrain_token");
    // eslint-disable-next-line react-hooks/set-state-in-effect -- hydration-safe one-time read
    if (savedToken) setToken(savedToken);
    const savedHistory = window.localStorage.getItem("aibrain_history");
    if (savedHistory) {
      try {
        setHistory(JSON.parse(savedHistory) as HistoryEntry[]);
      } catch {
        window.localStorage.removeItem("aibrain_history");
      }
    }
  }, []);

  useEffect(() => {
    window.localStorage.setItem("aibrain_history", JSON.stringify(history.slice(0, 40)));
  }, [history]);

  const refresh = useCallback(async () => {
    try {
      const response = await fetch("/api/status", {
        cache: "no-store",
        headers: token ? { "x-aibrain-token": token } : {},
      });
      const data = (await response.json()) as Status & { error?: string; detail?: string };
      if (!response.ok) {
        setNotice(describeError(data.error, data.detail));
        setStatus((current) => ({
          ...current,
          online: false,
          agentDetail: data.error === "web_token_not_configured" ? "Konsole gesperrt" : "nicht angemeldet",
        }));
        return;
      }
      setStatus(data);
      setUpdatedAt(Date.now());
      setNow(Date.now());
    } catch {
      setStatus((current) => ({ ...current, online: false, agentDetail: "Statusabfrage fehlgeschlagen" }));
    }
  }, [token]);

  useEffect(() => {
    const first = setTimeout(() => void refresh(), 0);
    timer.current = setInterval(() => {
      setNow(Date.now());
      void refresh();
    }, 3000);
    return () => {
      clearTimeout(first);
      if (timer.current) clearInterval(timer.current);
    };
  }, [refresh]);

  const send = useCallback(
    async (command: string, label?: string) => {
      setBusy(command);
      setNotice(null);
      try {
        const response = await fetch("/api/command", {
          method: "POST",
          headers: {
            "content-type": "application/json",
            ...(token ? { "x-aibrain-token": token } : {}),
          },
          body: JSON.stringify({ command }),
        });
        const data = (await response.json()) as { ok: boolean; output?: string; error?: string };
        setHistory((entries) =>
          [
            {
              at: new Date().toLocaleTimeString("de-DE", { hour12: false }),
              command: label ?? command,
              ok: data.ok,
              output: data.ok ? (data.output ?? "") : (data.error ?? "unbekannter Fehler"),
            },
            ...entries,
          ].slice(0, 40),
        );
        if (!data.ok) setNotice(data.error ?? "Befehl fehlgeschlagen");
        await refresh();
      } catch (error) {
        setNotice(error instanceof Error ? error.message : String(error));
      } finally {
        setBusy(null);
      }
    },
    [refresh, token],
  );

  const bot = status.bot;
  const agentBusy = status.agentState !== "idle" && status.agentState !== "unknown";
  const secondsAgo = updatedAt && now ? Math.max(0, Math.round((now - updatedAt) / 1000)) : null;
  const resultState = status.lastResult.startsWith("FAIL")
    ? { label: "fehlgeschlagen", className: "text-accent" }
    : status.lastResult.startsWith("OK")
      ? { label: "bestätigt", className: "text-ok" }
      : { label: "kein Ergebnis", className: "text-ink-dim" };

  return (
    <div className="flex min-h-screen flex-col">
      <header className="border-b hairline bg-surface">
        <div className="mx-auto flex h-14 max-w-[1200px] items-center justify-between px-5 sm:px-8">
          <div className="flex items-center gap-3">
            <Link href="/" className="inline-flex items-center gap-1.5 text-[13px] text-ink-soft hover:text-ink">
              <ArrowLeft size={14} strokeWidth={1.5} /> AIBrain
            </Link>
            <span className="h-4 w-px bg-[var(--color-line)]" />
            <span className="text-[14px] font-medium">Konsole</span>
          </div>
          <div className="flex items-center gap-3">
            <span className="mono hidden text-[11.5px] text-ink-dim sm:inline">
              {status.rcon.host}:{status.rcon.port}
            </span>
            <span className="inline-flex items-center gap-2 text-[12.5px]">
              <span className={`marker ${status.online ? "marker-ok" : "marker-idle"}`} aria-hidden />
              <span className={status.online ? "text-ink" : "text-ink-dim"}>
                {status.online ? "online" : "offline"}
              </span>
            </span>
            <button
              onClick={refresh}
              className="inline-flex h-8 items-center gap-1.5 border hairline bg-surface px-2.5 text-[12px] text-ink-soft transition-colors hover:text-ink"
              type="button"
            >
              <RefreshCw size={13} strokeWidth={1.5} /> Neu laden
            </button>
          </div>
        </div>
      </header>

      <main className="mx-auto w-full max-w-[1200px] flex-1 px-5 py-6 sm:px-8">
        {notice && (
          <div className="mb-4 border-l-2 border-accent bg-surface px-3 py-2 text-[12.5px] text-ink-soft">{notice}</div>
        )}

        {/* Vier klare Statuskacheln */}
        <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
          <div className="border hairline bg-surface p-4">
            <div className="flex items-center gap-1.5 text-[11.5px] text-ink-dim">
              <Activity size={12} strokeWidth={1.5} /> Agent
            </div>
            <div className={`mt-1.5 text-[19px] font-medium ${agentBusy ? "text-accent" : ""}`}>
              {STATE_LABEL[status.agentState]}
            </div>
            <div className="mono mt-0.5 truncate text-[11px] text-ink-dim">{status.agentDetail || "—"}</div>
          </div>
          <div className="border hairline bg-surface p-4">
            <div className="flex items-center gap-1.5 text-[11.5px] text-ink-dim">
              <Heart size={12} strokeWidth={1.5} /> Leben
              <Utensils size={11} strokeWidth={1.5} className="ml-1" /> Hunger
            </div>
            <div className="mono mt-1.5 text-[19px] font-medium">
              {bot ? `${bot.health.toFixed(0)} · ${bot.food}` : "—"}
            </div>
            <div className="mono mt-0.5 text-[11px] text-ink-dim">{bot ? bot.mode : "kein Spieler"}</div>
          </div>
          <div className="border hairline bg-surface p-4">
            <div className="flex items-center gap-1.5 text-[11.5px] text-ink-dim">
              <MapPin size={12} strokeWidth={1.5} /> Position
            </div>
            <div className="mono mt-1.5 text-[15px] font-medium">
              {bot ? bot.pos.map((value) => value.toFixed(0)).join(" ") : "—"}
            </div>
            <div className="mono mt-0.5 text-[11px] text-ink-dim">
              {bot ? bot.dimension.replace("minecraft:", "") : "—"}
            </div>
          </div>
          <div className="border hairline bg-surface p-4">
            <div className="flex items-center gap-1.5 text-[11.5px] text-ink-dim">
              <Bot size={12} strokeWidth={1.5} /> Aufgabe
            </div>
            <div className="mt-1.5 truncate text-[13.5px] font-medium">{bot?.task || "keine"}</div>
            <div className="mono mt-0.5 truncate text-[11px] text-ink-dim">{bot?.name ?? "nicht gespawnt"}</div>
          </div>
        </div>

        <div className="mt-6 grid gap-6 lg:grid-cols-[minmax(0,1.1fr)_minmax(0,0.9fr)]">
          {/* Steuerung */}
          <section>
            <h2 className="text-[13px] font-medium text-ink-dim">Neue Aufgabe</h2>
            <div className="mt-2 border hairline bg-surface">
              <textarea
                value={task}
                onChange={(event) => setTask(event.target.value)}
                rows={3}
                placeholder="Beschreibe die Aufgabe. Koordinaten, Blocknamen und Mengen machen sie eindeutig."
                className="w-full resize-none bg-transparent px-4 py-3 text-[13.5px] leading-relaxed outline-none placeholder:text-ink-dim"
              />
              <div className="flex flex-wrap items-center justify-between gap-2 border-t hairline px-4 py-2.5">
                <div className="flex flex-wrap gap-1.5">
                  {EXAMPLES.map((example) => (
                    <button
                      key={example}
                      onClick={() => setTask(example)}
                      type="button"
                      className="border hairline px-2 py-0.5 text-[11px] text-ink-soft transition-colors hover:text-ink"
                    >
                      {example.length > 34 ? `${example.slice(0, 34)}…` : example}
                    </button>
                  ))}
                </div>
                <div className="flex items-center gap-2">
                  <button
                    onClick={() => send("aibrain stop", "aibrain stop")}
                    disabled={!status.online || !agentBusy || busy !== null}
                    className="inline-flex h-8 items-center gap-1.5 border hairline px-2.5 text-[12px] text-ink-soft transition-colors hover:text-ink disabled:opacity-40"
                    type="button"
                  >
                    <CircleStop size={12} strokeWidth={1.5} /> Stopp
                  </button>
                  <button
                    onClick={() => send(`aibrain task ${task.trim()}`, `aibrain task “${task.trim()}”`)}
                    disabled={!task.trim() || !status.online || agentBusy || busy !== null}
                    className="inline-flex h-8 items-center gap-1.5 bg-ink px-3 text-[12px] font-medium text-surface transition-colors hover:bg-[#2b2f38] disabled:opacity-40"
                    type="button"
                  >
                    <Play size={12} strokeWidth={1.75} /> Starten
                  </button>
                </div>
              </div>
            </div>

            <h2 className="mt-5 text-[13px] font-medium text-ink-dim">Szenarien (ein Klick)</h2>
            <div className="mt-2 flex flex-wrap gap-2">
              {SCENARIOS.map((scenario) => (
                <button
                  key={scenario.label}
                  onClick={() => send(`aibrain task ${scenario.task}`, scenario.label)}
                  disabled={!status.online || agentBusy || busy !== null}
                  type="button"
                  className="border hairline bg-surface px-3 py-1.5 text-[12px] text-ink-soft transition-colors hover:text-ink disabled:opacity-40"
                >
                  {scenario.label}
                </button>
              ))}
            </div>

            <div className="mt-4 flex flex-wrap items-center gap-2 text-[12px]">
              <button
                onClick={() => send("aibrain spawn ConsoleBot", "aibrain spawn ConsoleBot")}
                disabled={!status.online || busy !== null}
                type="button"
                className="inline-flex h-8 items-center gap-1.5 border hairline px-2.5 text-ink-soft hover:text-ink disabled:opacity-40"
              >
                <Plus size={12} strokeWidth={1.5} /> Spieler spawnen
              </button>
              <button
                onClick={() => {
                  if (window.confirm("Virtuellen Spieler vom Server entfernen?")) {
                    send("aibrain remove", "aibrain remove");
                  }
                }}
                disabled={!status.online || busy !== null}
                type="button"
                className="inline-flex h-8 items-center gap-1.5 border hairline px-2.5 text-ink-dim hover:text-accent disabled:opacity-40"
              >
                <Trash2 size={12} strokeWidth={1.5} /> Entfernen
              </button>
            </div>

            <div className="mt-4 border hairline bg-surface px-3 py-2.5">
              <label className="flex items-center gap-2 text-[11.5px] text-ink-dim">
                <KeyRound size={12} strokeWidth={1.5} /> Control-Token
                <input
                  value={token}
                  onChange={(event) => setToken(event.target.value)}
                  placeholder="AIBRAIN_WEB_TOKEN"
                  type="password"
                  className="mono ml-auto h-7 w-40 border hairline bg-paper px-2 text-[11.5px] outline-none placeholder:text-ink-dim"
                />
                <button
                  onClick={() => {
                    window.sessionStorage.setItem("aibrain_token", token);
                    setNotice(token ? "Token in diesem Browser gespeichert" : "Token geleert");
                  }}
                  type="button"
                  className="h-7 border hairline px-2 text-[11.5px] text-ink-soft hover:text-ink"
                >
                  Speichern
                </button>
              </label>
            </div>
          </section>

          {/* Live */}
          <section>
            <div className="flex items-center justify-between">
              <h2 className="text-[13px] font-medium text-ink-dim">Live</h2>
              <span className="mono text-[11px] text-ink-dim">
                {status.online ? `aktualisiert vor ${secondsAgo ?? 0}s` : "getrennt"}
              </span>
            </div>
            <div className="mt-2 border hairline bg-surface">
              <div className="border-b hairline px-4 py-2.5">
                <div className="text-[11.5px] text-ink-dim">aktueller Schritt</div>
                <div className="mono mt-1 min-h-[18px] text-[12px]">{status.agentDetail || "—"}</div>
              </div>
              <div className="px-4 py-2.5">
                <div className="flex items-center justify-between">
                  <div className="text-[11.5px] text-ink-dim">letztes Ergebnis</div>
                  <span className={`mono text-[11px] ${resultState.className}`}>{resultState.label}</span>
                </div>
                <p className="mono mt-1 max-h-[260px] overflow-y-auto whitespace-pre-wrap break-words text-[11.5px] leading-relaxed text-ink-soft">
                  {status.lastResult && status.lastResult !== "agent idle"
                    ? status.lastResult
                    : status.online
                      ? "noch kein Lauf abgeschlossen"
                      : status.error ?? "nicht verbunden"}
                </p>
              </div>
            </div>
            <p className="mt-3 text-[11.5px] leading-relaxed text-ink-dim">
              Das Stundenlabor spielt automatisch neue Szenarien und schreibt sie nach{" "}
              <span className="mono">docs/PROGRESS.md</span>.
            </p>
          </section>
        </div>

        {/* Verlauf */}
        <section className="mt-6 border hairline bg-surface">
          <div className="flex items-center justify-between border-b hairline px-4 py-2.5">
            <div className="flex items-center gap-2 text-[13px] font-medium">
              <Terminal size={13} strokeWidth={1.5} className="text-ink-soft" /> Verlauf dieser Sitzung
            </div>
            <button
              onClick={() => setHistory([])}
              className="text-[11.5px] text-ink-dim transition-colors hover:text-ink"
              type="button"
            >
              leeren
            </button>
          </div>
          <div className="max-h-[260px] overflow-y-auto px-4 py-2">
            {history.length === 0 && (
              <p className="py-5 text-center text-[12px] text-ink-dim">
                Befehle aus diesem Browser erscheinen hier und überleben einen Reload.
              </p>
            )}
            {history.map((entry, index) => (
              <div className="border-b hairline py-2 last:border-b-0" key={`${entry.at}-${index}`}>
                <div className="flex items-baseline gap-2">
                  <span className={`marker ${entry.ok ? "marker-ok" : "marker"}`} aria-hidden />
                  <span className="mono text-[11px] text-ink-dim">{entry.at}</span>
                  <span className="mono truncate text-[11.5px]">{entry.command}</span>
                </div>
                <p className="mono ml-[18px] mt-1 whitespace-pre-wrap break-words text-[11px] leading-relaxed text-ink-soft">
                  {entry.output || "—"}
                </p>
              </div>
            ))}
          </div>
        </section>
      </main>
    </div>
  );
}
