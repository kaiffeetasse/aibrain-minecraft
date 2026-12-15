"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { ArrowLeft, Loader2 } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";

type Detail = {
  ok: boolean;
  instance: { id: string; name: string; server: string; role: string; createdAt: number; status: "running" | "stopped" };
  role: {
    id: string; displayName: string; icon: string; priceTier: string;
    capabilities: { can: string[]; cannot: string[] };
    tools: string[]; skills: string[]; limits: { maxSteps: number };
  };
  live: { state: Record<string, unknown> | null; inventory: Record<string, number> } | null;
};

function fmtDate(ts: number): string {
  return new Date(ts).toLocaleString("de-DE", { dateStyle: "short", timeStyle: "short" });
}

export function InstanceDetail({ id }: { id: string }) {
  const router = useRouter();
  const [data, setData] = useState<Detail | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  const load = useCallback(() => {
    void fetch(`/api/instances/${encodeURIComponent(id)}`, { cache: "no-store" })
      .then(async (response) => {
        const body = (await response.json()) as Detail & { detail?: string };
        if (!response.ok || !body.ok) throw new Error(body.detail ?? `HTTP ${response.status}`);
        setData(body);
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

  const { instance, role, live } = data;
  const state = (live?.state ?? {}) as {
    pos?: number[]; health?: number; food?: number; dimension?: string; detail?: string; name?: string;
  };
  const running = instance.status === "running";

  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Link href="/agents" className="flex items-center gap-1.5 text-[12.5px] text-muted hover:text-fg">
          <ArrowLeft size={14} /> Agenten
        </Link>
        <div className="flex items-center gap-2">
          <Button variant="secondary" size="sm" onClick={() => void start()} disabled={busy !== null || running} data-testid="instance-start">
            {busy === "start" ? <Loader2 size={13} className="animate-spin" /> : null}
            {running ? "Läuft" : "Starten"}
          </Button>
          <Button variant="danger" size="sm" onClick={() => void remove()} disabled={busy !== null} data-testid="instance-delete">
            Löschen
          </Button>
        </div>
      </div>

      <div className="flex items-center gap-3">
        <span className="grid h-11 w-11 place-items-center rounded-[10px] bg-surface-2 text-[24px]" aria-hidden>
          {role.icon || "•"}
        </span>
        <div>
          <h2 className="text-[15px] font-semibold">{instance.name}</h2>
          <p className="text-[12px] text-muted">Instanz {instance.id}</p>
        </div>
        <Badge tone={running ? "ok" : "neutral"} className="ml-auto">
          {running ? "läuft" : "gestoppt"}
        </Badge>
      </div>

      {message ? <p className="text-[12px] text-warn" role="status">{message}</p> : null}

      <section className="rounded-[10px] border border-line bg-surface p-4" data-testid="instance-settings">
        <p className="eyebrow mb-2">Einstellungen</p>
        <dl className="grid grid-cols-[120px_minmax(0,1fr)] gap-x-3 gap-y-1.5 text-[12.5px]">
          <dt className="text-muted">Server</dt>
          <dd className="font-mono">{instance.server}</dd>
          <dt className="text-muted">Spezialisierung</dt>
          <dd>
            {role.icon} {role.displayName} <span className="text-muted">({role.priceTier === "allrounder" ? "Alleskönner" : role.id})</span>
          </dd>
          <dt className="text-muted">Angelegt</dt>
          <dd>{fmtDate(instance.createdAt)}</dd>
          <dt className="text-muted">Schritte</dt>
          <dd>{role.limits.maxSteps ? `max. ${role.limits.maxSteps} pro Aufgabe` : "unbegrenzt"}</dd>
        </dl>
      </section>

      {running && live?.state ? (
        <section className="rounded-[10px] border border-line bg-surface p-4" data-testid="instance-live">
          <p className="eyebrow mb-2">Live</p>
          <dl className="grid grid-cols-[120px_minmax(0,1fr)] gap-x-3 gap-y-1.5 text-[12.5px]">
            <dt className="text-muted">Position</dt>
            <dd className="font-mono">{state.pos?.map((v) => Math.round(v)).join(" / ") ?? "—"}</dd>
            <dt className="text-muted">Leben / Hunger</dt>
            <dd className="font-mono">{state.health ?? "?"} / {state.food ?? "?"}</dd>
            <dt className="text-muted">Welt</dt>
            <dd className="font-mono">{(state.dimension ?? "").replace("minecraft:", "") || "—"}</dd>
            <dt className="text-muted">Status</dt>
            <dd>{state.detail ?? "—"}</dd>
          </dl>
          {live.inventory && Object.keys(live.inventory).length ? (
            <p className="mt-3 flex flex-wrap gap-1.5">
              {Object.entries(live.inventory).slice(0, 18).map(([item, count]) => (
                <span key={item} className="rounded-full border border-line bg-surface-2 px-2 py-0.5 text-[11px] text-muted">
                  {item} <span className="font-mono text-fg">{count}</span>
                </span>
              ))}
            </p>
          ) : null}
        </section>
      ) : null}

      <section className="rounded-[10px] border border-line bg-surface p-4">
        <p className="eyebrow mb-2">Was {role.displayName} kann</p>
        <div className="grid gap-4 sm:grid-cols-2">
          <ul className="flex flex-col gap-1 text-[12px] text-muted">
            {role.capabilities.can.length ? role.capabilities.can.map((item) => <li key={item}>• {item}</li>) : <li>—</li>}
          </ul>
          <div>
            <p className="mb-1 text-[11px] text-muted">Kann nicht:</p>
            <p className="text-[12px] text-muted">
              {role.capabilities.cannot.length ? role.capabilities.cannot.join(" · ") : "nichts eingeschränkt"}
            </p>
          </div>
        </div>
        {role.tools.length ? (
          <p className="mt-3 flex flex-wrap gap-1.5">
            {role.tools.map((tool) => (
              <span key={tool} className="rounded-full border border-line bg-surface-2 px-2 py-0.5 font-mono text-[11px] text-muted">
                {tool}
              </span>
            ))}
          </p>
        ) : null}
      </section>
    </div>
  );
}
