"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { ArrowLeft, Droplet, Heart, Loader2, MapPin, Globe2 } from "lucide-react";

import { LogStream } from "@/components/log-stream";
import { McInventory } from "@/components/mc-inventory";
import { WorldMap } from "@/components/world-map";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";

type Task = {
  text: string;
  status: string;
  startedAt: number | null;
  finishedAt: number | null;
};

type Detail = {
  ok: boolean;
  instance: { id: string; name: string; server: string; role: string; createdAt: number; status: "running" | "stopped" };
  role: {
    id: string; displayName: string; icon: string; priceTier: string;
    capabilities: { can: string[]; cannot: string[] };
    tools: string[]; skills: string[]; limits: { maxSteps: number };
  };
  task: Task | null;
  queued: number;
  live: { state: Record<string, unknown> | null; inventory: Record<string, number> } | null;
};

function fmtDate(ts: number): string {
  return new Date(ts).toLocaleString("de-DE", { dateStyle: "short", timeStyle: "short" });
}

function fmtDuration(ms: number): string {
  const total = Math.max(0, Math.round(ms / 1000));
  const minutes = Math.floor(total / 60);
  const seconds = total % 60;
  return minutes > 0 ? `${minutes} min ${seconds} s` : `${seconds} s`;
}

const TASK_STATUS: Record<string, { label: string; tone: "accent" | "warn" | "ok" | "danger" | "neutral" }> = {
  running: { label: "läuft", tone: "accent" },
  queued: { label: "wartet", tone: "warn" },
  done: { label: "erledigt", tone: "ok" },
  failed: { label: "fehlgeschlagen", tone: "danger" },
};

function Kpi({
  icon, label, value, sub, subClass,
}: { icon: React.ReactNode; label: string; value: string; sub?: string; subClass?: string }) {
  return (
    <div className="flex items-start gap-2.5 rounded-[10px] border border-line bg-surface px-3 py-2.5">
      <span className="mt-0.5 text-muted" aria-hidden>{icon}</span>
      <div className="min-w-0">
        <p className="eyebrow leading-none">{label}</p>
        <p className="mt-1 truncate font-mono text-[13px] text-fg" title={value}>{value}</p>
        {sub ? <p className={`truncate text-[11px] ${subClass ?? "text-muted"}`}>{sub}</p> : null}
      </div>
    </div>
  );
}

/** Detailseite: Auftrag, Log, Karte, Inventar, Einstellungen — ein Dashboard. */
export function InstanceDashboard({ id }: { id: string }) {
  const router = useRouter();
  const [data, setData] = useState<Detail | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [now, setNow] = useState(() => Date.now());

  const load = useCallback(() => {
    void fetch(`/api/instances/${encodeURIComponent(id)}`, { cache: "no-store" })
      .then(async (response) => {
        const body = (await response.json()) as Detail & { detail?: string };
        if (!response.ok || !body.ok) throw new Error(body.detail ?? `HTTP ${response.status}`);
        setData(body);
        setNow(Date.now());
        setError(null);
      })
      .catch((err: unknown) => setError(err instanceof Error ? err.message : "konnte Instanz nicht laden"));
  }, [id]);

  useEffect(() => {
    load();
    const timer = window.setInterval(load, 4000);
    return () => window.clearInterval(timer);
  }, [load]);

  async function start() {
    if (!data) return;
    setBusy("start");
    setMessage(null);
    try {
      const response = await fetch("/api/agent/start", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ server: data.instance.server, task: "" }),
      });
      const body = (await response.json().catch(() => ({}))) as { ok?: boolean; detail?: string; error?: string };
      if (!response.ok || !body.ok) {
        setMessage(body.detail ?? body.error ?? `HTTP ${response.status}`);
      } else {
        setMessage("Instanz gestartet.");
        load();
      }
    } catch (err: unknown) {
      setMessage(err instanceof Error ? err.message : "Netzwerkfehler");
    } finally {
      setBusy(null);
    }
  }

  async function remove() {
    setBusy("delete");
    try {
      const response = await fetch(`/api/instances/${encodeURIComponent(id)}`, { method: "DELETE" });
      const body = (await response.json().catch(() => ({}))) as { ok?: boolean; detail?: string };
      if (!response.ok || !body.ok) {
        setMessage(body.detail ?? `HTTP ${response.status}`);
        return;
      }
      router.push("/agents");
    } catch (err: unknown) {
      setMessage(err instanceof Error ? err.message : "Netzwerkfehler");
    } finally {
      setBusy(null);
    }
  }

  if (error) {
    return (
      <div className="flex flex-col gap-3">
        <Link href="/agents" className="flex items-center gap-1.5 text-[12.5px] text-muted hover:text-fg">
          <ArrowLeft size={14} /> Agenten
        </Link>
        <p className="text-[12.5px] text-danger" role="alert">{error}</p>
      </div>
    );
  }
  if (!data) {
    return (
      <p className="flex items-center gap-2 text-[12.5px] text-muted">
        <Loader2 size={14} className="animate-spin" /> Instanz wird geladen …
      </p>
    );
  }

  const { instance, role, live, task, queued } = data;
  const state = (live?.state ?? {}) as {
    pos?: number[]; health?: number; food?: number; dimension?: string; detail?: string;
  };
  const running = instance.status === "running";
  const taskBadge = task ? TASK_STATUS[task.status] ?? { label: task.status, tone: "neutral" as const } : null;
  const taskDuration =
    task?.startedAt ? (task.finishedAt ?? (task.status === "running" ? now : task.startedAt)) - task.startedAt : null;

  return (
    <div className="flex flex-col gap-4">
      {/* Kopfzeile */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Link href="/agents" className="flex items-center gap-1.5 text-[12.5px] text-muted hover:text-fg">
          <ArrowLeft size={14} /> Agenten
        </Link>
        <div className="flex items-center gap-2">
          {running ? null : (
            <Button variant="primary" size="sm" onClick={() => void start()} disabled={busy !== null} data-testid="instance-start">
              {busy === "start" ? <Loader2 size={13} className="animate-spin" /> : null}
              Starten
            </Button>
          )}
          <Button variant="danger" size="sm" onClick={() => void remove()} disabled={busy !== null} data-testid="instance-delete">
            Löschen
          </Button>
        </div>
      </div>

      <div className="flex items-center gap-3">
        <span className="grid h-11 w-11 flex-none place-items-center rounded-[10px] bg-surface-2 text-[24px]" aria-hidden>
          {role.icon || "•"}
        </span>
        <div className="min-w-0">
          <h2 className="truncate text-[15px] font-semibold">{instance.name}</h2>
          <p className="text-[12px] text-muted">{instance.server}</p>
        </div>
        <Badge tone={running ? "ok" : "neutral"} className="ml-auto">
          {running ? "läuft" : "gestoppt"}
        </Badge>
      </div>

      {message ? <p className="text-[12px] text-warn" role="status">{message}</p> : null}

      {/* Live-Kennzahlen */}
      {running && live?.state ? (
        <div className="grid grid-cols-2 gap-2 lg:grid-cols-4" data-testid="instance-live">
          <Kpi
            icon={<MapPin size={15} />}
            label="Position"
            value={(state.pos ?? []).map((v) => Math.round(v)).join(" / ") || "—"}
            sub={state.detail}
          />
          <Kpi
            icon={<Heart size={15} />}
            label="Leben"
            value={`${state.health ?? "?"} / 20`}
            sub={typeof state.health === "number" ? `${"♥".repeat(Math.ceil(state.health / 2))}${"♡".repeat(Math.max(0, 10 - Math.ceil(state.health / 2)))}` : undefined}
            subClass="text-[13px] tracking-[0.08em] text-[#e5484d]"
          />
          <Kpi
            icon={<Droplet size={15} />}
            label="Hunger"
            value={`${state.food ?? "?"} / 20`}
            sub={typeof state.food === "number" ? `${"●".repeat(Math.ceil(state.food / 2))}${"○".repeat(Math.max(0, 10 - Math.ceil(state.food / 2)))}` : undefined}
            subClass="text-[12px] tracking-[0.08em] text-[#d99a4e]"
          />
          <Kpi
            icon={<Globe2 size={15} />}
            label="Welt"
            value={(state.dimension ?? "").replace("minecraft:", "") || "—"}
          />
        </div>
      ) : null}

      {/* Hauptbereich */}
      <div className="grid gap-4 xl:grid-cols-[minmax(0,1.55fr)_minmax(300px,1fr)]">
        {/* Links: Auftrag + Log, darunter Karte */}
        <div className="flex min-w-0 flex-col gap-4">
          <section className="rounded-[10px] border border-line bg-surface p-4" data-testid="instance-task">
            <div className="flex items-start justify-between gap-3">
              <div className="min-w-0">
                <p className="eyebrow">Aktuelle Aufgabe</p>
                {task ? (
                  <p className="mt-1 break-words text-[13.5px] font-medium leading-snug">{task.text || "(ohne Text)"}</p>
                ) : (
                  <p className="mt-1 text-[12.5px] text-muted">Keine Aufgabe — der Agent wartet auf einen Auftrag.</p>
                )}
              </div>
              {taskBadge ? <Badge tone={taskBadge.tone}>{taskBadge.label}</Badge> : null}
            </div>
            {task ? (
              <p className="mt-1.5 flex flex-wrap gap-x-4 gap-y-1 text-[11.5px] text-muted">
                {task.startedAt ? <span>gestartet {new Date(task.startedAt).toLocaleTimeString("de-DE", { hour12: false })}</span> : null}
                {taskDuration !== null ? <span>Dauer {fmtDuration(taskDuration)}</span> : null}
                {queued > 0 ? <span>+{queued} in der Warteschlange</span> : null}
              </p>
            ) : null}

            <div className="mt-3 border-t border-line pt-3">
              <p className="eyebrow mb-2">Log</p>
              <LogStream compact />
            </div>
          </section>

          <section className="rounded-[10px] border border-line bg-surface p-4" data-testid="instance-map">
            <p className="eyebrow mb-2">Karte</p>
            {running ? (
              <WorldMap compact />
            ) : (
              <p className="rounded-lg border border-dashed border-line p-6 text-center text-[12.5px] text-muted">
                Karte erscheint, sobald die Instanz läuft.
              </p>
            )}
          </section>
        </div>

        {/* Rechts: Inventar, Einstellungen, Fähigkeiten */}
        <div className="flex min-w-0 flex-col gap-4">
          <section className="rounded-[10px] border border-line bg-surface p-4" data-testid="instance-inventory">
            <p className="eyebrow mb-2.5">Inventar</p>
            {running && live ? (
              <McInventory items={live.inventory ?? {}} />
            ) : (
              <p className="text-[12.5px] text-muted">Keine Live-Daten — die Instanz läuft nicht.</p>
            )}
          </section>

          <section className="rounded-[10px] border border-line bg-surface p-4" data-testid="instance-settings">
            <p className="eyebrow mb-2">Einstellungen</p>
            <dl className="grid grid-cols-[110px_minmax(0,1fr)] gap-x-3 gap-y-1.5 text-[12.5px]">
              <dt className="text-muted">Server</dt>
              <dd className="truncate font-mono" title={instance.server}>{instance.server}</dd>
              <dt className="text-muted">Spezialisierung</dt>
              <dd>
                {role.icon} {role.displayName}
                {role.priceTier === "allrounder" ? null : <span className="text-muted"> ({role.id})</span>}
              </dd>
              <dt className="text-muted">Angelegt</dt>
              <dd>{fmtDate(instance.createdAt)}</dd>
              <dt className="text-muted">Schritte</dt>
              <dd>{role.limits.maxSteps ? `max. ${role.limits.maxSteps} pro Aufgabe` : "unbegrenzt"}</dd>
            </dl>
          </section>

          <section className="rounded-[10px] border border-line bg-surface p-4">
            <p className="eyebrow mb-2">Was {role.displayName} kann</p>
            <ul className="flex flex-col gap-1 text-[12px] text-muted">
              {role.capabilities.can.length ? role.capabilities.can.map((item) => <li key={item}>• {item}</li>) : <li>—</li>}
            </ul>
            <p className="mt-2 text-[12px] text-muted">
              <span className="text-[11px]">Kann nicht: </span>
              {role.capabilities.cannot.length ? role.capabilities.cannot.join(" · ") : "nichts eingeschränkt"}
            </p>
            {role.tools.length ? (
              <details className="mt-3">
                <summary className="cursor-pointer text-[12px] text-muted hover:text-fg">Werkzeuge ({role.tools.length})</summary>
                <p className="mt-2 flex flex-wrap gap-1.5">
                  {role.tools.map((tool) => (
                    <span key={tool} className="rounded-full border border-line bg-surface-2 px-2 py-0.5 font-mono text-[11px] text-muted">
                      {tool}
                    </span>
                  ))}
                </p>
              </details>
            ) : null}
          </section>
        </div>
      </div>
    </div>
  );
}
