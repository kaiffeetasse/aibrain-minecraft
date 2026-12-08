"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import { describeError } from "@/lib/error-text";

type SessionInfo = { host: string; port: number; bot: string; connectedForSeconds: number };
type State = { players: string; status: string; bot: string } | null;
type Answer = {
  ok: boolean;
  error?: string;
  detail?: string;
  output?: string;
  session?: SessionInfo | null;
  state?: State;
};

const STORAGE = "aibrain.session";

export default function ConnectPage() {
  const [host, setHost] = useState("127.0.0.1");
  const [port, setPort] = useState("25576");
  const [password, setPassword] = useState("");
  const [bot, setBot] = useState("AIBrain");
  const [token, setToken] = useState("");
  const [task, setTask] = useState("chop 10 logs");
  const [session, setSession] = useState<SessionInfo | null>(null);
  const [state, setState] = useState<State>(null);
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const timer = useRef<ReturnType<typeof setInterval> | null>(null);

  useEffect(() => {
    // One-time, hydration-safe read of browser storage (see dashboard).
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setToken(sessionStorage.getItem("aibrain_token") ?? "");
    const saved = localStorage.getItem(STORAGE);
    if (!saved) return;
    try {
      const parsed = JSON.parse(saved) as { host?: string; port?: string; bot?: string };
      if (parsed.host) setHost(parsed.host);
      if (parsed.port) setPort(parsed.port);
      if (parsed.bot) setBot(parsed.bot);
    } catch {
      /* ignore a broken localStorage entry */
    }
  }, []);

  const call = useCallback(
    async (body: Record<string, unknown>, method = "POST"): Promise<Answer> => {
      const response = await fetch("/api/session", {
        method,
        headers: {
          "content-type": "application/json",
          ...(token ? { "x-aibrain-token": token } : {}),
        },
        body: method === "DELETE" ? undefined : JSON.stringify(body),
      });
      return (await response.json().catch(() => ({ ok: false, error: `HTTP ${response.status}` }))) as Answer;
    },
    [token],
  );

  const refresh = useCallback(async () => {
    const answer = await call({}, "GET");
    if (answer.session) setSession(answer.session);
    if (answer.state) setState(answer.state);
  }, [call]);

  useEffect(() => {
    if (timer.current) clearInterval(timer.current);
    if (!session) return;
    timer.current = setInterval(() => {
      void refresh();
    }, 2000);
    return () => {
      if (timer.current) clearInterval(timer.current);
    };
  }, [session, refresh]);

  async function connect() {
    setMessage("");
    if (!token.trim()) {
      setMessage(describeError("unauthorized", undefined));
      return;
    }
    setBusy(true);
    sessionStorage.setItem("aibrain_token", token);
    localStorage.setItem(STORAGE, JSON.stringify({ host, port, bot }));
    const answer = await call({ action: "connect", host, port: Number(port), password, bot });
    setBusy(false);
    if (answer.ok && answer.session) {
      setSession(answer.session);
      setState(answer.state ?? null);
      setMessage("Verbunden. Jetzt Bot spawnen und Aufgabe geben.");
      setPassword("");
    } else {
      setMessage(describeError(answer.error, answer.detail));
    }
  }

  async function run(action: "spawn" | "task" | "remove") {
    setBusy(true);
    setMessage("");
    const answer = await call(action === "task" ? { action, task } : { action });
    setBusy(false);
    if (answer.state) setState(answer.state);
    setMessage(answer.ok ? (answer.output || "erledigt") : describeError(answer.error, answer.detail));
  }

  async function runLumberjack() {
    setBusy(true);
    setMessage("");
    const answer = await call({ action: "skill", skill: "gather_wood", args: { count: 10 } });
    setBusy(false);
    if (answer.state) setState(answer.state);
    setMessage(answer.ok ? (answer.output || "Holzfäller gestartet") : describeError(answer.error, answer.detail));
  }

  async function disconnect() {
    await call({}, "DELETE");
    setSession(null);
    setState(null);
    setMessage("Session beendet.");
  }

  return (
    <main className="mx-auto flex max-w-5xl flex-col gap-6 p-6">
      <header>
        <h1 className="text-2xl font-semibold">Agent in deinen Server einladen</h1>
        <p className="text-sm opacity-70">
          Server-Adresse und RCON-Zugang eingeben. Der Agent läuft als echter Spieler auf dem Server;
          du schaust in deinem eigenen Minecraft-Client zu.
        </p>
      </header>

      <section className="grid gap-3 rounded-xl border border-black/10 p-4 dark:border-white/15 md:grid-cols-2">
        <label className="flex flex-col gap-1 text-sm">
          Server-IP / Host
          <input className="rounded border px-3 py-2" value={host} onChange={(e) => setHost(e.target.value)} />
        </label>
        <label className="flex flex-col gap-1 text-sm">
          RCON-Port
          <input className="rounded border px-3 py-2" value={port} onChange={(e) => setPort(e.target.value)} />
        </label>
        <label className="flex flex-col gap-1 text-sm">
          RCON-Passwort
          <input
            className="rounded border px-3 py-2"
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            placeholder="wird nur im Speicher gehalten"
          />
        </label>
        <label className="flex flex-col gap-1 text-sm">
          Bot-Name
          <input className="rounded border px-3 py-2" value={bot} onChange={(e) => setBot(e.target.value)} />
        </label>
        <label className="flex flex-col gap-1 text-sm md:col-span-2">
          Control-Token (AIBRAIN_WEB_TOKEN, Pflicht)
          <input
            className="rounded border px-3 py-2"
            type="password"
            value={token}
            onChange={(e) => setToken(e.target.value)}
            placeholder="ohne Token antwortet die Konsole mit 401"
          />
        </label>
        <div className="flex gap-2 md:col-span-2">
          <button
            className="rounded bg-emerald-600 px-4 py-2 text-white disabled:opacity-50"
            onClick={connect}
            disabled={busy}
          >
            Verbinden
          </button>
          {session && (
            <button className="rounded border px-4 py-2" onClick={disconnect} disabled={busy}>
              Trennen
            </button>
          )}
        </div>
      </section>

      {message && <p className="rounded bg-black/5 px-3 py-2 text-sm dark:bg-white/10">{message}</p>}

      {session && (
        <section className="grid gap-3 rounded-xl border border-black/10 p-4 dark:border-white/15">
          <div className="flex flex-wrap items-center justify-between gap-2 text-sm">
            <span>
              <strong>{session.bot}</strong> @ {session.host}:{session.port} · seit{" "}
              {Math.floor(session.connectedForSeconds / 60)} min
            </span>
            <span className="rounded bg-black/5 px-2 py-1 dark:bg-white/10">{state?.players ?? "…"}</span>
          </div>
          <pre className="max-h-40 overflow-auto rounded bg-black/5 p-3 text-xs dark:bg-white/10">
            {state?.status ?? "kein Status"}
          </pre>

          <div className="flex flex-wrap gap-2">
            <button className="rounded border px-4 py-2" onClick={() => run("spawn")} disabled={busy}>
              Bot spawnen
            </button>
            <button
              className="rounded bg-amber-600 px-4 py-2 text-white disabled:opacity-50"
              onClick={runLumberjack}
              disabled={busy}
            >
              Holzfäller: 10 Holz (ohne LLM)
            </button>
            <button className="rounded border px-4 py-2" onClick={() => run("remove")} disabled={busy}>
              Bot entfernen
            </button>
          </div>

          <div className="flex flex-col gap-2 md:flex-row">
            <input
              className="flex-1 rounded border px-3 py-2"
              value={task}
              onChange={(e) => setTask(e.target.value)}
              placeholder="z. B. chop 10 logs"
            />
            <button
              className="rounded bg-emerald-600 px-4 py-2 text-white disabled:opacity-50"
              onClick={() => run("task")}
              disabled={busy}
            >
              Aufgabe starten
            </button>
          </div>
          <p className="text-xs opacity-60">
            Live zuschauen: in Minecraft auf denselben Server joinen. Der Status oben aktualisiert sich alle 2 Sekunden.
          </p>
        </section>
      )}
    </main>
  );
}
