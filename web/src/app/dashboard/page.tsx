"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import Link from "next/link";
import {
  CircleStop,
  FlaskConical,
  KeyRound,
  Play,
  Plus,
  Terminal,
  Trash2,
} from "lucide-react";

import { Badge, StatusDot } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardBody, CardHead } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { loginWithToken } from "@/lib/client-auth";
import { describeError } from "@/lib/error-text";
import { EventFeed } from "./_components/EventFeed";
import { HistoryPanel } from "./_components/HistoryPanel";
import { InventoryList } from "./_components/InventoryList";
import { MiniMap } from "./_components/MiniMap";
import { QueuePanel, type QueueJob } from "./_components/QueuePanel";
import { StatusTiles } from "./_components/StatusTiles";
import { useLive } from "./_components/useLive";

type HistoryEntry = { at: string; command: string; ok: boolean; output: string };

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

const MODE_LABEL = {
  connecting: "verbinde…",
  live: "live",
  polling: "Polling 3 s",
  offline: "getrennt",
} as const;

/** Last `move_to` target in the event stream, for the cross on the map. */
function targetFromEvents(events: { type: string; data?: Record<string, unknown> }[]): [number, number] | null {
  for (let index = events.length - 1; index >= 0; index -= 1) {
    const event = events[index];
    if (event.type !== "tool_call" || event.data?.name !== "move_to") continue;
    const args = event.data.args;
    let parsed: Record<string, unknown> | null = null;
    try {
      parsed = typeof args === "string" ? (JSON.parse(args) as Record<string, unknown>) : ((args as Record<string, unknown>) ?? null);
    } catch {
      continue;
    }
    const x = Number(parsed?.x ?? Number.NaN);
    const z = Number(parsed?.z ?? Number.NaN);
    if (Number.isFinite(x) && Number.isFinite(z)) return [x, z];
  }
  return null;
}

export default function Dashboard() {
  const [task, setTask] = useState("");
  const [token, setToken] = useState("");
  const [busy, setBusy] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [consoleHistory, setConsoleHistory] = useState<HistoryEntry[]>([]);
  const [historyKey, setHistoryKey] = useState(0);
  const [now, setNow] = useState<number | null>(null);
  const seenTasks = useRef(0);

  const { snapshot, events, mode, retry } = useLive(token);

  useEffect(() => {
    const saved = window.localStorage.getItem("aibrain_history");
    if (!saved) return;
    try {
      // eslint-disable-next-line react-hooks/set-state-in-effect -- hydration-safe one-time read
      setConsoleHistory(JSON.parse(saved) as HistoryEntry[]);
    } catch {
      window.localStorage.removeItem("aibrain_history");
    }
  }, []);

  useEffect(() => {
    window.localStorage.setItem("aibrain_history", JSON.stringify(consoleHistory.slice(0, 40)));
  }, [consoleHistory]);

  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(timer);
  }, []);

  // A finished task is the moment the history grows: reload then, not on a timer.
  const finishedSeen = useMemo(() => events.filter((event) => event.type === "task_finished").length, [events]);
  useEffect(() => {
    if (finishedSeen > seenTasks.current) {
      seenTasks.current = finishedSeen;
      setHistoryKey((key) => key + 1);
    }
  }, [finishedSeen]);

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
        const data = (await response.json()) as { ok: boolean; output?: string; error?: string; detail?: string };
        setConsoleHistory((entries) =>
          [
            {
              at: new Date().toLocaleTimeString("de-DE", { hour12: false }),
              command: label ?? command,
              ok: data.ok,
              output: data.ok ? (data.output ?? "") : describeError(data.error, data.detail),
            },
            ...entries,
          ].slice(0, 40),
        );
        if (!data.ok) setNotice(describeError(data.error, data.detail));
        setHistoryKey((key) => key + 1);
      } catch (error) {
        setNotice(error instanceof Error ? error.message : String(error));
      } finally {
        setBusy(null);
      }
    },
    [token],
  );

  const online = snapshot?.online ?? false;
  const agentBusy = (snapshot?.agent.state ?? "unknown") !== "idle" && (snapshot?.agent.state ?? "unknown") !== "unknown";
  const lastResult = snapshot?.agent.lastResult ?? "";
  const secondsAgo = snapshot ? Math.max(0, Math.round(((now ?? snapshot.ts) - snapshot.ts) / 1000)) : null;
  const resultState = lastResult.startsWith("FAIL")
    ? { label: "fehlgeschlagen", tone: "danger" as const }
    : lastResult.startsWith("OK")
      ? { label: "bestätigt", tone: "ok" as const }
      : { label: "kein Ergebnis", tone: "neutral" as const };
  const queue = (snapshot?.queue ?? []) as QueueJob[];
  const refreshQueue = useCallback(() => setHistoryKey((key) => key + 1), []);
  const target = useMemo(() => targetFromEvents(events), [events]);

  return (
    <div className="flex min-w-0 flex-col gap-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="eyebrow">Übersicht</p>
          <h2 className="mt-1 text-[19px] font-semibold tracking-[-0.01em]">Was der Agent gerade tut</h2>
        </div>
        <div className="flex items-center gap-2">
          <Badge tone={online && mode === "live" ? "ok" : online ? "warn" : "danger"} dot>
            {online ? MODE_LABEL[mode] : MODE_LABEL.offline}
          </Badge>
          {snapshot?.online && secondsAgo !== null ? (
            <span className="mono text-[11px] text-muted">vor {secondsAgo} s</span>
          ) : null}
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

      <StatusTiles snapshot={snapshot} />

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
                  disabled={!online || !agentBusy || busy !== null}
                >
                  <CircleStop size={12} strokeWidth={1.6} /> Stopp
                </Button>
                <Button
                  variant="primary"
                  size="sm"
                  onClick={() => void send(`aibrain task ${task.trim()}`, `aibrain task “${task.trim()}”`)}
                  disabled={!task.trim() || !online || busy !== null}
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
                    disabled={!online || busy !== null}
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
                disabled={!online || busy !== null}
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
                disabled={!online || busy !== null}
              >
                <Trash2 size={12} strokeWidth={1.6} /> Entfernen
              </Button>
            </div>

            <div className="border-t border-line pt-3">
              <div className="flex items-center justify-between">
                <p className="text-[11.5px] text-muted">letztes Ergebnis</p>
                <Badge tone={resultState.tone}>{resultState.label}</Badge>
              </div>
              <p className="mono mt-1 max-h-[160px] overflow-y-auto whitespace-pre-wrap break-words text-[11.5px] leading-relaxed text-muted">
                {lastResult && lastResult !== "agent idle"
                  ? lastResult
                  : online
                    ? "noch kein Lauf abgeschlossen"
                    : (snapshot?.error ?? "nicht verbunden")}
              </p>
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
                onClick={async () => {
                  const result = token ? await loginWithToken(token) : ({ ok: true } as const);
                  setNotice(
                    result.ok
                      ? "Angemeldet — der Code liegt nur im Cookie, nicht im Browser-Speicher"
                      : "Code falsch oder Server gesperrt",
                  );
                  if (result.ok) retry();
                }}
              >
                Speichern
              </Button>
            </div>
          </CardBody>
        </Card>

        <div className="flex min-w-0 flex-col gap-4">
          <EventFeed events={events} />
          <MiniMap
            trail={snapshot?.trail}
            pos={snapshot?.bot?.pos ?? null}
            target={target}
            offline={snapshot?.online === false}
          />
        </div>
      </div>

      <div className="grid grid-cols-1 gap-4 xl:grid-cols-2">
        <InventoryList inventory={snapshot?.bot?.inventory} />
        <QueuePanel token={token} queue={queue} onChanged={refreshQueue} />
      </div>

      <HistoryPanel token={token} refreshKey={historyKey} />

      <Card>
        <CardHead
          title={
            <span className="inline-flex items-center gap-1.5">
              <Terminal size={13} strokeWidth={1.6} className="text-muted" /> Konsole dieser Sitzung
            </span>
          }
          hint="Befehle aus diesem Browser, überleben einen Reload"
          action={
            <Button variant="ghost" size="sm" onClick={() => setConsoleHistory([])}>
              leeren
            </Button>
          }
        />
        <CardBody className="max-h-[300px] overflow-y-auto">
          {consoleHistory.length === 0 ? (
            <p className="py-5 text-center text-[12px] text-muted">Noch kein Befehl in dieser Sitzung.</p>
          ) : null}
          {consoleHistory.map((entry, index) => (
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
