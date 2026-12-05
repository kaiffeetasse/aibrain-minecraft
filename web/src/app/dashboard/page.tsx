"use client";

import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";
import {
  ArrowLeft,
  Bot,
  CircleStop,
  Crosshair,
  KeyRound,
  Loader2,
  Play,
  RefreshCw,
  Terminal,
  Trash2,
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

const EXAMPLES = [
  "Mine 8 oak logs near you and report the count",
  "Build a 3x3 plank platform at 20 -60 20 and verify it",
  "Craft a chest and place it at 22 -60 22",
];

const EMPTY: Status = {
  online: false,
  agentState: "unknown",
  agentDetail: "connecting",
  lastResult: "",
  bot: null,
  rcon: { host: "127.0.0.1", port: 25575, configured: false },
};

function stateLabel(state: Status["agentState"]): { text: string; className: string } {
  switch (state) {
    case "idle":
      return { text: "idle", className: "text-ink-soft" };
    case "thinking":
      return { text: "thinking", className: "text-accent" };
    case "acting":
      return { text: "acting", className: "text-accent" };
    case "busy":
      return { text: "busy", className: "text-accent" };
    default:
      return { text: "offline", className: "text-ink-dim" };
  }
}

export default function Dashboard() {
  const [status, setStatus] = useState<Status>(EMPTY);
  const [task, setTask] = useState("");
  const [history, setHistory] = useState<HistoryEntry[]>([]);
  const [token, setToken] = useState("");
  const [busy, setBusy] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [updatedAt, setUpdatedAt] = useState<number | null>(null);
  const timer = useRef<ReturnType<typeof setInterval> | null>(null);

  useEffect(() => {
    const saved = window.localStorage.getItem("aibrain_token");
    if (saved) setToken(saved);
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
      const response = await fetch("/api/status", { cache: "no-store" });
      const data = (await response.json()) as Status;
      setStatus(data);
      setUpdatedAt(Date.now());
    } catch {
      setStatus((current) => ({ ...current, online: false, agentDetail: "status request failed" }));
    }
  }, []);

  useEffect(() => {
    refresh();
    timer.current = setInterval(refresh, 3000);
    return () => {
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
              output: data.ok ? (data.output ?? "") : (data.error ?? "unknown error"),
            },
            ...entries,
          ].slice(0, 40),
        );
        if (!data.ok) setNotice(data.error ?? "command failed");
        await refresh();
      } catch (error) {
        setNotice(error instanceof Error ? error.message : String(error));
      } finally {
        setBusy(null);
      }
    },
    [refresh, token],
  );

  const saveToken = () => {
    window.localStorage.setItem("aibrain_token", token);
    setNotice(token ? "Token saved in this browser" : "Token cleared");
  };

  const state = stateLabel(status.agentState);
  const bot = status.bot;
  const agentBusy = status.agentState !== "idle" && status.agentState !== "unknown";
  const secondsAgo = updatedAt ? Math.max(0, Math.round((Date.now() - updatedAt) / 1000)) : null;
  const resultState = status.lastResult.startsWith("FAIL")
    ? { label: "failed", className: "text-accent" }
    : status.lastResult.startsWith("OK")
      ? { label: "verified", className: "text-ok" }
      : { label: "no result", className: "text-ink-dim" };

  return (
    <div className="flex min-h-screen flex-col">
      <header className="border-b hairline bg-surface">
        <div className="mx-auto flex h-16 max-w-[1440px] items-center justify-between px-5 sm:px-8">
          <div className="flex items-center gap-4">
            <Link href="/" className="inline-flex items-center gap-1.5 text-[13px] text-ink-soft hover:text-ink">
              <ArrowLeft size={14} strokeWidth={1.5} /> AIBrain
            </Link>
            <span className="h-4 w-px bg-[var(--color-line)]" />
            <span className="text-[14px] font-medium">Console</span>
          </div>
          <div className="flex items-center gap-4">
            <span className="mono hidden text-[11.5px] text-ink-dim sm:inline">
              rcon {status.rcon.host}:{status.rcon.port}
            </span>
            <span className="inline-flex items-center gap-2 text-[12.5px]">
              <span className={`marker ${status.online ? "marker-ok" : "marker-idle"}`} aria-hidden />
              <span className={status.online ? "text-ink" : "text-ink-dim"}>
                {status.online ? "server reachable" : "offline"}
              </span>
            </span>
            <button
              onClick={refresh}
              className="inline-flex h-8 items-center gap-1.5 border hairline bg-surface px-2.5 text-[12px] text-ink-soft transition-colors hover:text-ink"
              type="button"
            >
              <RefreshCw size={13} strokeWidth={1.5} /> Refresh
            </button>
          </div>
        </div>
      </header>

      <div className="mx-auto grid w-full max-w-[1440px] flex-1 gap-0 px-0 lg:grid-cols-[260px_minmax(0,1fr)]">
        <aside className="border-b hairline px-5 py-6 sm:px-8 lg:border-b-0 lg:border-r lg:px-6">
          <div className="text-[11.5px] font-medium text-ink-dim">Virtual player</div>
          <div className="mt-2 flex items-center gap-2">
            <Bot size={15} strokeWidth={1.5} className="text-ink-soft" />
            <span className="text-[14px] font-medium">{bot?.name ?? "not spawned"}</span>
          </div>
          <div className="mt-3 space-y-1.5 text-[12.5px]">
            <div className="flex justify-between">
              <span className="text-ink-dim">state</span>
              <span className={state.className}>{state.text}</span>
            </div>
            <div className="flex justify-between">
              <span className="text-ink-dim">mode</span>
              <span className="mono">{bot?.mode || "—"}</span>
            </div>
            <div className="flex justify-between">
              <span className="text-ink-dim">health</span>
              <span className="mono">{bot ? bot.health.toFixed(1) : "—"}</span>
            </div>
            <div className="flex justify-between">
              <span className="text-ink-dim">food</span>
              <span className="mono">{bot ? bot.food : "—"}</span>
            </div>
          </div>

          <div className="mt-5 border-t hairline pt-4">
            <div className="text-[11.5px] font-medium text-ink-dim">Position</div>
            <div className="mono mt-1.5 text-[12.5px]">
              {bot ? bot.pos.map((value) => value.toFixed(1)).join("  ") : "—  —  —"}
            </div>
            <div className="mono mt-1 text-[11px] text-ink-dim">{bot?.dimension || ""}</div>
          </div>

          <div className="mt-5 border-t hairline pt-4">
            <div className="flex items-center gap-1.5 text-[11.5px] font-medium text-ink-dim">
              <KeyRound size={12} strokeWidth={1.5} /> Control token
            </div>
            <input
              value={token}
              onChange={(event) => setToken(event.target.value)}
              placeholder="optional"
              className="mono mt-2 h-8 w-full border hairline bg-paper px-2 text-[12px] outline-none placeholder:text-ink-dim"
              type="password"
            />
            <button
              onClick={saveToken}
              className="mt-2 h-8 w-full border hairline text-[12px] text-ink-soft transition-colors hover:text-ink"
              type="button"
            >
              Save in browser
            </button>
            <p className="mt-2 text-[11px] leading-snug text-ink-dim">
              Only needed when AIBRAIN_WEB_TOKEN is set on the service.
            </p>
          </div>
        </aside>

        <main className="px-5 py-6 sm:px-8">
          {notice && (
            <div className="mb-4 border-l-2 border-accent bg-surface px-3 py-2 text-[12.5px] text-ink-soft">
              {notice}
            </div>
          )}

          <section className="grid gap-4 xl:grid-cols-[minmax(0,1fr)_360px]">
            <div className="border hairline bg-surface">
              <div className="flex items-center justify-between border-b hairline px-4 py-3">
                <div className="flex items-center gap-2 text-[13px] font-medium">
                  <Crosshair size={14} strokeWidth={1.5} className="text-ink-soft" /> Task
                </div>
                <span className={`mono text-[11px] ${agentBusy ? "text-accent" : "text-ink-dim"}`}>
                  {agentBusy ? status.agentDetail || "running" : "ready"}
                </span>
              </div>
              <div className="p-4">
                <textarea
                  value={task}
                  onChange={(event) => setTask(event.target.value)}
                  rows={4}
                  placeholder="Describe the job. Coordinates, block ids and counts make it deterministic."
                  className="w-full resize-y border hairline bg-paper px-3 py-2 text-[13.5px] leading-relaxed outline-none placeholder:text-ink-dim"
                />
                <div className="mt-2 flex flex-wrap gap-2">
                  {EXAMPLES.map((example) => (
                    <button
                      key={example}
                      onClick={() => setTask(example)}
                      className="border hairline px-2 py-1 text-[11.5px] text-ink-soft transition-colors hover:text-ink"
                      type="button"
                    >
                      {example}
                    </button>
                  ))}
                </div>
                <div className="mt-4 flex flex-wrap items-center gap-2">
                  <button
                    onClick={() => send(`aibrain task ${task.trim()}`, `aibrain task “${task.trim()}”`)}
                    disabled={!task.trim() || !status.online || agentBusy || busy !== null}
                    className="inline-flex h-9 items-center gap-2 bg-ink px-3.5 text-[13px] font-medium text-surface transition-colors hover:bg-[#2b2f38] disabled:opacity-40"
                    type="button"
                  >
                    {busy?.startsWith("aibrain task") ? (
                      <Loader2 size={14} className="animate-spin" strokeWidth={1.75} />
                    ) : (
                      <Play size={14} strokeWidth={1.75} />
                    )}
                    Run task
                  </button>
                  <button
                    onClick={() => send("aibrain stop", "aibrain stop")}
                    disabled={!status.online || !agentBusy || busy !== null}
                    title={agentBusy ? "Cancel the running task" : "No task is running"}
                    className="inline-flex h-9 items-center gap-2 border border-[var(--color-accent)] px-3 text-[13px] text-accent transition-colors hover:bg-[#f7e9e6] disabled:opacity-40"
                    type="button"
                  >
                    <CircleStop size={14} strokeWidth={1.5} /> Stop
                  </button>
                  <span className="mx-1 h-5 w-px bg-[var(--color-line)]" />
                  <button
                    onClick={() => send("aibrain spawn ConsoleBot", "aibrain spawn ConsoleBot")}
                    disabled={!status.online || busy !== null}
                    className="inline-flex h-9 items-center gap-2 px-2 text-[12.5px] text-ink-soft transition-colors hover:text-ink disabled:opacity-40"
                    type="button"
                  >
                    Spawn player
                  </button>
                  <button
                    onClick={() => {
                      if (window.confirm("Remove the virtual player from the server?")) {
                        send("aibrain remove", "aibrain remove");
                      }
                    }}
                    disabled={!status.online || busy !== null}
                    className="inline-flex h-9 items-center gap-2 px-2 text-[12.5px] text-ink-dim transition-colors hover:text-accent disabled:opacity-40"
                    type="button"
                  >
                    <Trash2 size={14} strokeWidth={1.5} /> Remove
                  </button>
                </div>
              </div>
            </div>

            <div className="border hairline bg-surface">
              <div className="flex items-center justify-between border-b hairline px-4 py-3">
                <span className="text-[13px] font-medium">Last result</span>
                <span className={`mono text-[11px] ${resultState.className}`}>{resultState.label}</span>
              </div>
              <div className="px-4 py-3">
                <p className="mono max-h-[210px] overflow-y-auto whitespace-pre-wrap break-words text-[11.5px] leading-relaxed text-ink-soft">
                  {status.lastResult && status.lastResult !== "agent idle"
                    ? status.lastResult
                    : status.online
                      ? "no task completed yet"
                      : status.error ?? "not connected"}
                </p>
              </div>
              <div className="border-t hairline px-4 py-3">
                <div className="flex items-center justify-between text-[11.5px] text-ink-dim">
                  <span>RCON</span>
                  <span className="mono">{status.rcon.configured ? "configured" : "no password"}</span>
                </div>
                <div className="mt-1 flex items-center justify-between text-[11.5px] text-ink-dim">
                  <span>auto refresh</span>
                  <span className="mono">3 s · updated {secondsAgo ?? 0}s ago</span>
                </div>
              </div>
            </div>
          </section>

          <section className="mt-4 border hairline bg-surface">
            <div className="flex items-center justify-between border-b hairline px-4 py-3">
              <div className="flex items-center gap-2 text-[13px] font-medium">
                <Terminal size={14} strokeWidth={1.5} className="text-ink-soft" /> Session commands
              </div>
              <button
                onClick={() => setHistory([])}
                className="text-[11.5px] text-ink-dim transition-colors hover:text-ink"
                type="button"
              >
                clear
              </button>
            </div>
            <div className="max-h-[320px] overflow-y-auto px-4 py-2">
              {history.length === 0 && (
                <p className="py-6 text-center text-[12.5px] text-ink-dim">
                  Commands you send from this browser appear here and survive a reload.
                </p>
              )}
              {history.map((entry, index) => (
                <div className="border-b hairline py-2.5 last:border-b-0" key={`${entry.at}-${index}`}>
                  <div className="flex items-baseline gap-2">
                    <span className={`marker ${entry.ok ? "marker-ok" : "marker"}`} aria-hidden />
                    <span className="mono text-[11px] text-ink-dim">{entry.at}</span>
                    <span className="mono truncate text-[12px]">{entry.command}</span>
                  </div>
                  <p className="mono ml-[18px] mt-1 whitespace-pre-wrap break-words text-[11.5px] leading-relaxed text-ink-soft">
                    {entry.output || "—"}
                  </p>
                </div>
              ))}
            </div>
          </section>
        </main>
      </div>
    </div>
  );
}
