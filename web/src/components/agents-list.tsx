"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import {
  Activity,
  Footprints,
  Loader2,
  MapPin,
  Pickaxe,
  Plus,
  Target,
  TriangleAlert,
  type LucideIcon,
} from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";

type Row = {
  id: string;
  name: string;
  status: "running" | "stopped";
  activity: { kind: string; text: string } | null;
  task: { text: string; title?: string | null; status: string } | null;
  queued: number;
};

const ACTIVITY_ICONS: Record<string, LucideIcon> = {
  dig: Pickaxe,
  walk: Footprints,
  idle: MapPin,
  warn: TriangleAlert,
  misc: Activity,
};

const TASK_LABEL: Record<string, string> = {
  running: "läuft",
  queued: "wartet",
  done: "erledigt",
  failed: "fehlgeschlagen",
};

/**
 * Übersicht der Agenten: Name, aktuelle Tätigkeit und Auftrag — knapp pro
 * Zeile. Server-Adresse und Spezialisierung stehen nur in der Detailansicht.
 */
export function AgentsList() {
  const router = useRouter();
  const [rows, setRows] = useState<Row[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(() => {
    void fetch("/api/instances", { cache: "no-store" })
      .then(async (response) => {
        const body = (await response.json()) as { ok?: boolean; instances?: Row[]; detail?: string };
        if (!response.ok || !body.ok) throw new Error(body.detail ?? `HTTP ${response.status}`);
        setRows(body.instances ?? []);
        setError(null);
      })
      .catch((err: unknown) => setError(err instanceof Error ? err.message : "konnte Agenten nicht laden"));
  }, []);

  useEffect(() => {
    load();
    const timer = window.setInterval(load, 4000);
    return () => window.clearInterval(timer);
  }, [load]);

  if (error) {
    return (
      <p className="text-[12.5px] text-danger" role="alert">
        {error}
      </p>
    );
  }
  if (!rows) {
    return (
      <p className="flex items-center gap-2 text-[12.5px] text-muted">
        <Loader2 size={14} className="animate-spin" /> Agenten werden geladen …
      </p>
    );
  }

  const gridCols = "sm:grid-cols-[160px_minmax(0,1.1fr)_minmax(0,1fr)_84px]";

  return (
    <div className="flex flex-col gap-3">
      <div className="flex items-center justify-between gap-3">
        <p className="text-[12.5px] text-muted">
          {rows.length === 0 ? "Kein Agent angelegt." : `${rows.length} ${rows.length === 1 ? "Agent" : "Agenten"}`}
        </p>
        <Button variant="primary" size="sm" onClick={() => router.push("/agents/neu")} data-testid="new-instance-button">
          <Plus size={14} strokeWidth={1.5} /> Neuer Agent
        </Button>
      </div>

      {rows.length === 0 ? (
        <div className="rounded-[10px] border border-dashed border-line p-6 text-center text-[12.5px] text-muted">
          Noch kein Agent. Mit „Neuer Agent“ Server-Adresse und Spezialisierung wählen.
        </div>
      ) : (
        <div className="flex flex-col gap-1.5">
          <div className={`hidden gap-3 px-3.5 text-[11px] text-muted sm:grid ${gridCols}`}>
            <span>Agent</span>
            <span>Aktivität</span>
            <span>Auftrag</span>
            <span className="text-right">Status</span>
          </div>

          <ul className="flex flex-col gap-1.5">
            {rows.map((row) => {
              const Icon = ACTIVITY_ICONS[row.activity?.kind ?? ""] ?? Activity;
              const running = row.status === "running";
              const taskText = row.task
                ? `${row.task.title || row.task.text || "(ohne Text)"}${row.task.status ? ` · ${TASK_LABEL[row.task.status] ?? row.task.status}` : ""}`
                : "kein Auftrag";
              return (
                <li key={row.id}>
                  <Link
                    href={`/agents/${encodeURIComponent(row.id)}`}
                    className={`flex flex-col gap-1.5 rounded-[10px] border border-line bg-surface px-3.5 py-2.5 transition-colors hover:bg-surface-2 sm:grid sm:items-center sm:gap-3 ${gridCols}`}
                    data-testid={`instance-row-${row.id}`}
                  >
                    {/* Name + Status (klein: Badge in der Zeile) */}
                    <span className="flex min-w-0 items-center justify-between gap-2">
                      <span className="flex min-w-0 items-center gap-2">
                        <span
                          className={running ? "h-2 w-2 flex-none rounded-full bg-ok" : "h-2 w-2 flex-none rounded-full bg-muted"}
                          aria-hidden
                        />
                        <span className="truncate text-[13px] font-medium">{row.name}</span>
                      </span>
                      <Badge tone={running ? "ok" : "neutral"} className="sm:hidden">
                        {running ? "läuft" : "gestoppt"}
                      </Badge>
                    </span>

                    {/* Aktuelles Tun */}
                    <span className="flex min-w-0 items-center gap-1.5 text-[12px] text-muted">
                      <Icon size={13} strokeWidth={1.5} className="flex-none" aria-hidden />
                      <span className="truncate">{row.activity ? row.activity.text : running ? "untätig" : "—"}</span>
                    </span>

                    {/* Ziel / Auftrag */}
                    <span className="flex min-w-0 items-center gap-1.5 text-[12px] text-muted">
                      <Target size={13} strokeWidth={1.5} className="flex-none" aria-hidden />
                      <span className="truncate" title={row.task?.text || undefined}>
                        {taskText}
                        {row.queued > 0 ? ` · +${row.queued}` : ""}
                      </span>
                    </span>

                    <Badge tone={running ? "ok" : "neutral"} className="hidden justify-self-end sm:inline-flex">
                      {running ? "läuft" : "gestoppt"}
                    </Badge>
                  </Link>
                </li>
              );
            })}
          </ul>
        </div>
      )}
    </div>
  );
}
