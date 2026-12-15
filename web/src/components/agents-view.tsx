"use client";

import { useCallback, useEffect, useState } from "react";
import { Loader2 } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";

type Role = {
  id: string;
  displayName: string;
  icon: string;
  priceTier: string;
  capabilities: { can: string[]; cannot: string[] };
  skills: string[];
  tools: string[];
  limits: { maxSteps: number };
};

type Bot = {
  reachable: boolean;
  name?: string | null;
  pos?: number[] | null;
  health?: number | null;
  food?: number | null;
  dimension?: string | null;
  detail?: string | null;
  inventory?: Record<string, number>;
  error?: string;
};

type Payload = {
  ok: boolean;
  default: string;
  roles: Role[];
  instance: {
    server: string | null;
    account: string | null;
    note: string | null;
    startedAt: number | null;
    bot: Bot;
  };
};

const TIER: Record<string, string> = {
  allrounder: "Allrounder",
  specialist: "Spezialist",
};

function fmtTier(tier: string): string {
  return TIER[tier] ?? tier;
}

export function AgentsView() {
  const [data, setData] = useState<Payload | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [selected, setSelected] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [result, setResult] = useState<{ ok: boolean; text: string } | null>(null);

  const load = useCallback(() => {
    void fetch("/api/agents", { cache: "no-store" })
      .then(async (response) => {
        const body = (await response.json()) as Payload & { detail?: string; error?: string };
        if (!response.ok || !body.ok) throw new Error(body.detail ?? body.error ?? `HTTP ${response.status}`);
        setData(body);
        setSelected((current) => current ?? body.default);
      })
      .catch((err: unknown) => setError(err instanceof Error ? err.message : "konnte Agenten nicht laden"));
  }, []);

  useEffect(() => {
    load();
    const timer = window.setInterval(load, 5000);
    return () => window.clearInterval(timer);
  }, [load]);

  const roles = data?.roles ?? [];
  const active = roles.find((role) => role.id === selected) ?? null;
  const bot = data?.instance.bot;

  async function choose(role: Role) {
    setBusy(role.id);
    setResult(null);
    try {
      const response = await fetch("/api/session", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ action: "role", role: role.id }),
      });
      const body = (await response.json().catch(() => ({}))) as { ok?: boolean; detail?: string; error?: string };
      if (response.status === 401 || response.status === 403) {
        setResult({ ok: false, text: body.detail ?? "Dafür musst du angemeldet sein — Zugangscode auf der Startseite eingeben." });
      } else if (!response.ok || !body.ok) {
        setResult({ ok: false, text: body.detail ?? body.error ?? `HTTP ${response.status}` });
      } else {
        setResult({ ok: true, text: `${role.displayName} ist jetzt der aktive Agent.` });
      }
    } catch (err: unknown) {
      setResult({ ok: false, text: err instanceof Error ? err.message : "Netzwerkfehler" });
    } finally {
      setBusy(null);
    }
  }

  if (error) {
    return (
      <p className="text-[12.5px] text-danger" role="alert">
        {error}
      </p>
    );
  }
  if (!data) {
    return (
      <p className="flex items-center gap-2 text-[12.5px] text-muted">
        <Loader2 size={14} className="animate-spin" /> Agenten werden geladen …
      </p>
    );
  }

  return (
    <div className="flex flex-col gap-5">
      {/* Laufende Instanz */}
      <section className="rounded-[10px] border border-line bg-surface-2 p-3.5">
        <p className="eyebrow mb-2">Laufende Instanz</p>
        <div className="flex flex-wrap items-center gap-x-5 gap-y-1.5 text-[12.5px]">
          <span className="flex items-center gap-2">
            <span className={bot?.reachable ? "h-2 w-2 rounded-full bg-ok" : "h-2 w-2 rounded-full bg-warn"} />
            <span className="font-medium">{bot?.name ?? data.instance.account ?? "kein Agent"}</span>
            <Badge tone={bot?.reachable ? "ok" : "warn"}>{bot?.reachable ? "live" : "nicht erreichbar"}</Badge>
          </span>
          {bot?.reachable ? (
            <>
              <span className="text-muted">
                Position <span className="font-mono text-fg">{bot.pos?.map((v) => Math.round(v)).join(" / ")}</span>
              </span>
              <span className="text-muted">
                HP <span className="font-mono text-fg">{bot.health ?? "?"}</span> · Hunger{" "}
                <span className="font-mono text-fg">{bot.food ?? "?"}</span>
              </span>
              <span className="text-muted">
                Welt <span className="font-mono text-fg">{(bot.dimension ?? "").replace("minecraft:", "")}</span>
              </span>
              {bot.detail ? <span className="text-muted">{bot.detail}</span> : null}
            </>
          ) : (
            <span className="text-muted">{bot?.error ?? "Client antwortet nicht"}</span>
          )}
        </div>
        {bot?.reachable && bot.inventory && Object.keys(bot.inventory).length > 0 ? (
          <p className="mt-2 flex flex-wrap gap-1.5">
            {Object.entries(bot.inventory).slice(0, 16).map(([item, count]) => (
              <span key={item} className="rounded-full border border-line bg-surface px-2 py-0.5 text-[11px] text-muted">
                {item} <span className="font-mono text-fg">{count}</span>
              </span>
            ))}
          </p>
        ) : null}
      </section>

      {/* Agenten-Liste */}
      <div className="grid grid-cols-2 gap-2 sm:grid-cols-3">
        {roles.map((role) => {
          const isActive = role.id === selected;
          return (
            <button
              key={role.id}
              type="button"
              onClick={() => {
                setSelected(role.id);
                setResult(null);
              }}
              className={`flex items-center gap-2.5 rounded-[10px] border px-3 py-2.5 text-left transition-colors ${
                isActive ? "border-accent bg-accent-soft text-fg" : "border-line bg-surface text-muted hover:bg-surface-2 hover:text-fg"
              }`}
              data-testid={`agent-card-${role.id}`}
            >
              <span className="grid h-8 w-8 flex-none place-items-center text-[18px]" aria-hidden>
                {role.icon || "•"}
              </span>
              <span className="min-w-0">
                <span className="block truncate text-[12.5px] font-medium">{role.displayName}</span>
                <span className="block text-[10.5px] text-muted">{fmtTier(role.priceTier)}</span>
              </span>
            </button>
          );
        })}
      </div>

      {/* Details des Gewählten */}
      {active ? (
        <section className="rounded-[10px] border border-line bg-surface p-4" data-testid="agent-details">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-3">
              <span className="grid h-10 w-10 place-items-center rounded-[8px] bg-surface-2 text-[22px]" aria-hidden>
                {active.icon || "•"}
              </span>
              <div>
                <h3 className="text-[14px] font-semibold">{active.displayName}</h3>
                <p className="text-[11.5px] text-muted">
                  {active.id} · {fmtTier(active.priceTier)}
                  {active.limits.maxSteps ? ` · max. ${active.limits.maxSteps} Schritte` : " · unbegrenzte Schritte"}
                </p>
              </div>
            </div>
            <Button variant="primary" size="sm" onClick={() => void choose(active)} disabled={busy !== null}>
              {busy === active.id ? <Loader2 size={13} className="animate-spin" /> : null}
              Als aktiven Agenten setzen
            </Button>
          </div>

          {result ? (
            <p className={`mt-3 text-[12px] ${result.ok ? "text-ok" : "text-warn"}`} role="status">
              {result.text}
            </p>
          ) : null}

          <div className="mt-4 grid gap-4 sm:grid-cols-2">
            <div>
              <p className="eyebrow mb-1.5">Kann</p>
              <ul className="flex flex-col gap-1 text-[12px] text-muted">
                {active.capabilities.can.length ? (
                  active.capabilities.can.map((item) => <li key={item}>• {item}</li>)
                ) : (
                  <li>—</li>
                )}
              </ul>
            </div>
            <div>
              <p className="eyebrow mb-1.5">Kann nicht</p>
              <ul className="flex flex-col gap-1 text-[12px] text-muted">
                {active.capabilities.cannot.length ? (
                  active.capabilities.cannot.map((item) => <li key={item}>• {item}</li>)
                ) : (
                  <li>—</li>
                )}
              </ul>
            </div>
          </div>

          {active.tools.length ? (
            <div className="mt-4">
              <p className="eyebrow mb-1.5">Werkzeuge ({active.tools.length})</p>
              <p className="flex flex-wrap gap-1.5">
                {active.tools.map((tool) => (
                  <span key={tool} className="rounded-full border border-line bg-surface-2 px-2 py-0.5 font-mono text-[11px] text-muted">
                    {tool}
                  </span>
                ))}
              </p>
            </div>
          ) : (
            <p className="mt-4 text-[12px] text-muted">Alle registrierten Werkzeuge — keine Einschränkung.</p>
          )}

          {active.skills.length ? (
            <div className="mt-4">
              <p className="eyebrow mb-1.5">Fähigkeiten</p>
              <p className="flex flex-wrap gap-1.5">
                {active.skills.map((skill) => (
                  <span key={skill} className="rounded-full border border-line bg-surface-2 px-2 py-0.5 font-mono text-[11px] text-muted">
                    {skill}
                  </span>
                ))}
              </p>
            </div>
          ) : null}
        </section>
      ) : null}
    </div>
  );
}
