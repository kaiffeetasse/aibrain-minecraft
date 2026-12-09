"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import {
  Activity,
  Bot,
  CircleStop,
  FlaskConical,
  Heart,
  KeyRound,
  MapPin,
  Play,
  Plus,
  Terminal,
  Trash2,
  Utensils,
} from "lucide-react";

import { Badge, StatusDot } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardBody, CardHead } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { describeError } from "@/lib/error-text";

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

/** The mod appends the last two results with " || "; identical halves are noise. */
function collapseResult(result: string): string {
  const parts = result.split(" || ").map((part) => part.trim());
  return parts.length > 1 && parts.every((part) => part === parts[0]) ? parts[0] : result;
}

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
      // Read the stored code as a fallback: on the first render `token` is still
      // empty, and a bare request would answer 401 before the effect catches up.
      const current = token || window.sessionStorage.getItem("aibrain_token") || "";
      const response = await fetch("/api/status", {
        cache: "no-store",
        headers: current ? { "x-aibrain-token": current } : {},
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
        const current = token || window.sessionStorage.getItem("aibrain_token") || "";
        const response = await fetch("/api/command", {
          method: "POST",
          headers: {
            "content-type": "application/json",
            ...(current ? { "x-aibrain-token": current } : {}),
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
    ? { label: "fehlgeschlagen", tone: "danger" as const }
    : status.lastResult.startsWith("OK")
      ? { label: "bestätigt", tone: "ok" as const }
      : { label: "kein Ergebnis", tone: "neutral" as const };

  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="eyebrow">Übersicht</p>
          <h2 className="mt-1 text-[19px] font-semibold tracking-[-0.01em]">Was der Agent gerade tut</h2>
        </div>
        <div className="flex items-center gap-2">
          <Badge tone={status.online ? "ok" : "warn"} dot>
            {status.online ? "verbunden" : "getrennt"}
          </Badge>
          <Link
            href="/runs"
            className="inline-flex h-8 items-center gap-1.5 rounded-[8px] border border-line bg-surface px-2.5 text-[12px] text-muted transition-colors hover:bg-surface-2 hover:text-fg"
          >
            <FlaskConical size={13} strokeWidth={1.8} /> Läufe
          </Link>
        </div>
      </div>

      {notice ? (
        <p className="border-l-2 border-accent bg-surface px-3 py-2 text-[12.5px] text-fg" role="status">
          {notice}
        </p>
      ) : null}

      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Card>
          <CardBody>
            <p className="flex items-center gap-1.5 text-[11.5px] text-muted">
              <Activity size={12} strokeWidth={1.6} /> Agent
            </p>
            <p className={`mt-1.5 text-[19px] font-medium ${agentBusy ? "text-accent" : ""}`}>
              {STATE_LABEL[status.agentState]}
            </p>
            <p className="mono mt-0.5 truncate text-[11px] text-muted">{status.agentDetail || "—"}</p>
          </CardBody>
        </Card>
        <Card>
          <CardBody>
            <p className="flex items-center gap-1.5 text-[11.5px] text-muted">
              <Heart size={12} strokeWidth={1.6} /> Leben
              <Utensils size={11} strokeWidth={1.6} className="ml-1" /> Hunger
            </p>
            <p className="mono mt-1.5 text-[19px] font-medium tabular-nums">
              {bot ? `${bot.health.toFixed(0)} · ${bot.food}` : "—"}
            </p>
            <p className="mono mt-0.5 text-[11px] text-muted">{bot ? bot.mode : "kein Spieler"}</p>
          </CardBody>
        </Card>
        <Card>
          <CardBody>
            <p className="flex items-center gap-1.5 text-[11.5px] text-muted">
              <MapPin size={12} strokeWidth={1.6} /> Position
            </p>
            <p className="mono mt-1.5 text-[15px] font-medium tabular-nums">
              {bot ? bot.pos.map((value) => value.toFixed(0)).join(" ") : "—"}
            </p>
            <p className="mono mt-0.5 text-[11px] text-muted">{bot ? bot.dimension.replace("minecraft:", "") : "—"}</p>
          </CardBody>
        </Card>
        <Card>
          <CardBody>
            <p className="flex items-center gap-1.5 text-[11.5px] text-muted">
              <Bot size={12} strokeWidth={1.6} /> Aufgabe
            </p>
            <p className="mt-1.5 truncate text-[13.5px] font-medium">{bot?.task || "keine"}</p>
            <p className="mono mt-0.5 truncate text-[11px] text-muted">{bot?.name ?? "nicht gespawnt"}</p>
          </CardBody>
        </Card>
      </div>

      <div className="grid grid-cols-1 gap-4 xl:grid-cols-[minmax(0,1.1fr)_minmax(0,0.9fr)]">
        <Card>
          <CardHead
            title="Neue Aufgabe"
            hint="Koordinaten, Blocknamen und Mengen machen sie eindeutig"
            action={
              <>
                <Button
                  variant="danger"
                  size="sm"
                  onClick={() => void send("aibrain stop", "aibrain stop")}
                  disabled={!status.online || !agentBusy || busy !== null}
                >
                  <CircleStop size={12} strokeWidth={1.6} /> Stopp
                </Button>
                <Button
                  variant="primary"
                  size="sm"
                  onClick={() => void send(`aibrain task ${task.trim()}`, `aibrain task “${task.trim()}”`)}
                  disabled={!task.trim() || !status.online || agentBusy || busy !== null}
                >
                  <Play size={12} strokeWidth={1.75} /> Starten
                </Button>
              </>
            }
          />
          <CardBody className="flex flex-col gap-3">
            <textarea
              value={task}
              onChange={(event) => setTask(event.target.value)}
              rows={3}
              placeholder="Beschreibe die Aufgabe. Koordinaten, Blocknamen und Mengen machen sie eindeutig."
              className="w-full resize-none rounded-[8px] border border-line bg-surface px-3 py-2.5 text-[13.5px] leading-relaxed outline-none placeholder:text-placeholder focus:border-accent"
            />
            <div className="flex flex-wrap gap-1.5">
              {EXAMPLES.map((example) => (
                <Button key={example} variant="ghost" size="sm" onClick={() => setTask(example)}>
                  {example.length > 32 ? `${example.slice(0, 32)}…` : example}
                </Button>
              ))}
            </div>

            <div>
              <p className="mb-1.5 text-[11.5px] text-muted">Szenarien (ein Klick)</p>
              <div className="flex flex-wrap gap-2">
                {SCENARIOS.map((scenario) => (
                  <Button
                    key={scenario.label}
                    variant="secondary"
                    size="sm"
                    onClick={() => void send(`aibrain task ${scenario.task}`, scenario.label)}
                    disabled={!status.online || agentBusy || busy !== null}
                  >
                    {scenario.label}
                  </Button>
                ))}
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <Button
                variant="secondary"
                size="sm"
                onClick={() => void send("aibrain spawn ConsoleBot", "aibrain spawn ConsoleBot")}
                disabled={!status.online || busy !== null}
              >
                <Plus size={12} strokeWidth={1.6} /> Spieler spawnen
              </Button>
              <Button
                variant="ghost"
                size="sm"
                onClick={() => {
                  if (window.confirm("Virtuellen Spieler vom Server entfernen?")) {
                    void send("aibrain remove", "aibrain remove");
                  }
                }}
                disabled={!status.online || busy !== null}
              >
                <Trash2 size={12} strokeWidth={1.6} /> Entfernen
              </Button>
            </div>

            <div className="flex items-center gap-2 border-t border-line pt-3">
              <KeyRound size={12} strokeWidth={1.6} className="flex-none text-muted" />
              <span className="text-[11.5px] text-muted">Control-Token</span>
              <Input
                value={token}
                onChange={(event) => setToken(event.target.value)}
                placeholder="AIBRAIN_WEB_TOKEN"
                type="password"
                className="mono ml-auto h-7 w-40 text-[11.5px]"
              />
              <Button
                variant="secondary"
                size="sm"
                onClick={() => {
                  window.sessionStorage.setItem("aibrain_token", token);
                  setNotice(token ? "Token in diesem Browser gespeichert" : "Token geleert");
                }}
              >
                Speichern
              </Button>
            </div>
          </CardBody>
        </Card>

        <div className="flex flex-col gap-4">
          <Card>
            <CardHead
              title="Live"
              hint={status.online ? "aktualisiert alle 3 s" : "getrennt"}
              action={<StatusDot state={status.online ? "live" : "idle"} />}
            />
            <CardBody className="flex flex-col gap-3">
              <div>
                <p className="text-[11.5px] text-muted">aktueller Schritt</p>
                <p className="mono mt-1 min-h-[18px] text-[12px]">{status.agentDetail || "—"}</p>
              </div>
              <div className="border-t border-line pt-2.5">
                <div className="flex items-center justify-between">
                  <p className="text-[11.5px] text-muted">letztes Ergebnis</p>
                  <Badge tone={resultState.tone}>{resultState.label}</Badge>
                </div>
                <p className="mono mt-1 max-h-[260px] overflow-y-auto whitespace-pre-wrap break-words text-[11.5px] leading-relaxed text-muted">
                  {status.lastResult && status.lastResult !== "agent idle"
                    ? collapseResult(status.lastResult)
                    : status.online
                      ? "noch kein Lauf abgeschlossen"
                      : status.error ?? "nicht verbunden"}
                </p>
              </div>
              <p className="text-[11px] text-muted">
                {status.online ? `aktualisiert vor ${secondsAgo ?? 0} s` : "getrennt"} · Stundenlabor schreibt nach{" "}
                <Link href="/runs" className="text-accent underline-offset-2 hover:underline">
                  Läufe
                </Link>
              </p>
            </CardBody>
          </Card>
        </div>
      </div>

      <Card>
        <CardHead
          title={
            <span className="inline-flex items-center gap-1.5">
              <Terminal size={13} strokeWidth={1.6} className="text-muted" /> Verlauf dieser Sitzung
            </span>
          }
          hint="Befehle aus diesem Browser, überleben einen Reload"
          action={
            <Button variant="ghost" size="sm" onClick={() => setHistory([])}>
              leeren
            </Button>
          }
        />
        <CardBody className="max-h-[300px] overflow-y-auto">
          {history.length === 0 ? (
            <p className="py-5 text-center text-[12px] text-muted">Noch kein Befehl in dieser Sitzung.</p>
          ) : null}
          {history.map((entry, index) => (
            <div className="border-b border-line py-2 last:border-b-0" key={`${entry.at}-${index}`}>
              <div className="flex items-baseline gap-2">
                <StatusDot state={entry.ok ? "ok" : "warn"} />
                <span className="mono text-[11px] text-muted">{entry.at}</span>
                <span className="mono truncate text-[11.5px]">{entry.command}</span>
              </div>
              <p className="mono ml-[18px] mt-1 whitespace-pre-wrap break-words text-[11px] leading-relaxed text-muted">
                {entry.output || "—"}
              </p>
            </div>
          ))}
        </CardBody>
      </Card>
    </div>
  );
}
