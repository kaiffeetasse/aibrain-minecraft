"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { Loader2, Plus } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";

type Row = { id: string; name: string; status: "running" | "stopped" };

/**
 * Übersicht der Agenten-Instanzen: nur Name und Status. Server-Adresse und
 * Spezialisierung stehen bewusst nur in der Detailansicht.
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
      .catch((err: unknown) => setError(err instanceof Error ? err.message : "konnte Instanzen nicht laden"));
  }, []);

  useEffect(() => {
    load();
    const timer = window.setInterval(load, 5000);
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
        <Loader2 size={14} className="animate-spin" /> Instanzen werden geladen …
      </p>
    );
  }

  return (
    <div className="flex flex-col gap-3">
      <div className="flex items-center justify-between gap-3">
        <p className="text-[12.5px] text-muted">
          {rows.length === 0 ? "Keine Instanz angelegt." : `${rows.length} ${rows.length === 1 ? "Instanz" : "Instanzen"}`}
        </p>
        <Button variant="primary" size="sm" onClick={() => router.push("/agents/neu")} data-testid="new-instance-button">
          <Plus size={14} strokeWidth={2} /> Neue Instanz
        </Button>
      </div>

      {rows.length === 0 ? (
        <div className="rounded-[10px] border border-dashed border-line p-6 text-center text-[12.5px] text-muted">
          Noch keine Instanz. Mit „Neue Instanz“ Server-Adresse und Spezialisierung wählen.
        </div>
      ) : (
        <ul className="flex flex-col gap-2">
          {rows.map((row) => (
            <li key={row.id}>
              <Link
                href={`/agents/${encodeURIComponent(row.id)}`}
                className="flex items-center justify-between gap-3 rounded-[10px] border border-line bg-surface px-3.5 py-3 transition-colors hover:bg-surface-2"
                data-testid={`instance-row-${row.id}`}
              >
                <span className="flex min-w-0 items-center gap-2.5">
                  <span
                    className={row.status === "running" ? "h-2 w-2 flex-none rounded-full bg-ok" : "h-2 w-2 flex-none rounded-full bg-muted"}
                    aria-hidden
                  />
                  <span className="truncate text-[13px] font-medium">{row.name}</span>
                </span>
                <Badge tone={row.status === "running" ? "ok" : "neutral"}>
                  {row.status === "running" ? "läuft" : "gestoppt"}
                </Badge>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
