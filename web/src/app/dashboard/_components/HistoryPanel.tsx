"use client";

import { useCallback, useEffect, useState } from "react";
import { History } from "lucide-react";

import { Badge, StatusDot } from "@/components/ui/badge";
import { Card, CardBody, CardHead } from "@/components/ui/card";
import { TBody, TD, TH, THead, TR, Table } from "@/components/ui/table";

export type HistoryTask = {
  task_id: string;
  task?: string;
  source?: string;
  started?: string;
  ended?: string;
  duration_ms?: number;
  outcome?: string;
  detail?: string;
  llm?: { usd?: number; calls?: number; estimated?: boolean };
  tool_calls?: { total?: number };
};

function clock(iso?: string) {
  if (!iso) return "—";
  const date = new Date(iso);
  return Number.isNaN(date.getTime()) ? iso.slice(11, 19) : date.toLocaleTimeString("de-DE", { hour12: false });
}

function duration(ms?: number) {
  if (typeof ms !== "number" || ms < 0) return "—";
  return ms >= 60_000 ? `${(ms / 60_000).toFixed(1)} min` : `${(ms / 1000).toFixed(1)} s`;
}

/**
 * WEB-3 AC5: real task history from the mod (`usage.jsonl`), not the browser's
 * localStorage. Reload, new tab and a server restart show the same rows.
 */
export function HistoryPanel({ token, refreshKey }: { token: string; refreshKey: number }) {
  const [tasks, setTasks] = useState<HistoryTask[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [loaded, setLoaded] = useState(false);

  const load = useCallback(async () => {
    try {
      const response = await fetch("/api/history?limit=20", {
        cache: "no-store",
        headers: token ? { "x-aibrain-token": token } : {},
      });
      const data = (await response.json()) as { ok?: boolean; tasks?: HistoryTask[]; error?: string; detail?: string };
      if (!response.ok || !data.ok) {
        setError(
          data.error === "history_unavailable"
            ? "Der Server kennt den Verlauf nicht (Mod ohne `aibrain history`)."
            : (data.detail ?? data.error ?? "Verlauf nicht lesbar."),
        );
        return;
      }
      setError(null);
      setTasks(Array.isArray(data.tasks) ? data.tasks : []);
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : String(failure));
    } finally {
      setLoaded(true);
    }
  }, [token]);

  useEffect(() => {
    // Kick off after the render, so a slow RCON answer never blocks the paint.
    const timer = setTimeout(() => void load(), 0);
    return () => clearTimeout(timer);
  }, [load, refreshKey]);

  return (
    <Card>
      <CardHead
        title={
          <span className="inline-flex items-center gap-1.5">
            <History size={13} strokeWidth={1.6} className="text-muted" /> Verlauf
          </span>
        }
        hint="Aufgaben aus dem Mod, überleben Reload und Neustart"
      />
      <CardBody className="p-0">
        {error ? <p className="px-4 py-3 text-[12px] text-muted">{error}</p> : null}
        {!error && loaded && tasks.length === 0 ? (
          <p className="px-4 py-4 text-center text-[12px] text-muted">Noch keine Aufgabe abgeschlossen.</p>
        ) : null}
        {tasks.length > 0 ? (
          <Table>
            <THead>
              <TR>
                <TH>Zeit</TH>
                <TH>Aufgabe</TH>
                <TH>Ergebnis</TH>
                <TH align="right">Schritte</TH>
                <TH align="right">Dauer</TH>
                <TH align="right">Kosten</TH>
              </TR>
            </THead>
            <TBody>
              {tasks.map((task) => {
                const ok = (task.outcome ?? "").toLowerCase().startsWith("ok");
                const failed = (task.outcome ?? "").toLowerCase().startsWith("fail");
                return (
                  <TR key={task.task_id} className="[&>td]:py-2">
                    <TD className="mono whitespace-nowrap text-[11px] text-muted">
                      <span className="mr-1.5 inline-flex align-middle">
                        <StatusDot state={failed ? "warn" : ok ? "ok" : "idle"} />
                      </span>
                      {clock(task.started)}
                    </TD>
                    <TD className="max-w-[320px]">
                      <span className="block truncate text-[12px]" title={task.task} data-testid="history-row">
                        {(task.task ?? "").replace(/^"|"$/g, "") || "—"}
                      </span>
                      <span className="mono text-[10.5px] text-muted">{task.source ?? "?"}</span>
                    </TD>
                    <TD>
                      <Badge tone={failed ? "danger" : ok ? "ok" : "neutral"}>
                        {failed ? "fehlgeschlagen" : ok ? "bestätigt" : (task.outcome ?? "offen")}
                      </Badge>
                    </TD>
                    <TD align="right" className="mono tabular-nums text-[11.5px]">
                      {task.tool_calls?.total ?? "—"}
                    </TD>
                    <TD align="right" className="mono whitespace-nowrap tabular-nums text-[11.5px]">
                      {duration(task.duration_ms)}
                    </TD>
                    <TD align="right" className="mono whitespace-nowrap tabular-nums text-[11px] text-muted">
                      {typeof task.llm?.usd === "number" ? `${((task.llm.usd ?? 0) * 100).toFixed(2)} ¢` : "—"}
                    </TD>
                  </TR>
                );
              })}
            </TBody>
          </Table>
        ) : null}
      </CardBody>
    </Card>
  );
}
