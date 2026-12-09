"use client";

/**
 * WEB-6 6b: token and cost tiles fed by the mod telemetry (`/api/costs`).
 * Deliberately kept next to the lab table on `/runs` — one place for numbers,
 * no second dashboard. Missing prices read "Preis fehlt"; estimated USD "≈".
 */

import { useCallback, useEffect, useState } from "react";
import { Coins, RefreshCw } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardBody, CardHead } from "@/components/ui/card";
import { Table, TBody, TD, TH, THead, TR } from "@/components/ui/table";
import { fmtCost, fmtTokens, type CostBucket, type CostReport } from "@/lib/costs";
import { describeError } from "@/lib/error-text";

type Answer = CostReport & {
  ok: boolean;
  files: string[];
  missing: number;
  error?: string;
  detail?: string;
};

function when(started: string): string {
  if (!started) return "—";
  const at = new Date(started);
  if (Number.isNaN(at.getTime())) return started;
  return at.toLocaleString("de-DE", { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" });
}

function perHour(box: CostBucket): string {
  if (box.usdPerPlayHour === null) return "—";
  return fmtCost(box.usdPerPlayHour);
}

export function CostsPanel({ days = 7 }: { days?: number }) {
  const [data, setData] = useState<Answer | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [updatedAt, setUpdatedAt] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setNotice(null);
    try {
      const response = await fetch(`/api/costs?days=${days}`, { cache: "no-store" });
      const answer = (await response.json()) as Answer;
      if (!response.ok || !answer.ok) {
        setNotice(describeError(answer.error, answer.detail));
      } else {
        setData(answer);
        setUpdatedAt(new Date().toLocaleTimeString("de-DE", { hour12: false }));
      }
    } catch (error) {
      setNotice(error instanceof Error ? error.message : String(error));
    } finally {
      setLoading(false);
    }
  }, [days]);

  useEffect(() => {
    const first = setTimeout(() => void load(), 0);
    return () => clearTimeout(first);
  }, [load]);

  const today = data?.today;
  const week = data?.window;
  const recent = (data?.tasks ?? []).slice(0, 10);
  const average = week && week.tasks ? week.usd / week.tasks : null;
  const skills = data?.bySource.skill?.tasks ?? 0;

  return (
    <Card>
      <CardHead
        title={`Kosten der letzten ${days} Tage`}
        hint={
          data
            ? `Telemetrie ${data.files.length ? data.files.map((file) => file.split("/").slice(-4).join("/")).join(", ") : "nicht gefunden"} · Stand ${updatedAt ?? "—"}`
            : "lädt…"
        }
        action={
          <Button variant="secondary" size="sm" onClick={() => void load()} disabled={loading}>
            <RefreshCw size={13} strokeWidth={1.8} className={loading ? "animate-spin" : ""} /> Neu laden
          </Button>
        }
      />
      <CardBody className="flex flex-col gap-4">
        {notice ? (
          <p className="border-l-2 border-accent bg-surface px-3 py-2 text-[12.5px] text-fg" role="status">
            {notice}
          </p>
        ) : null}

        <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
          {[
            {
              label: "Heute",
              value: today ? fmtCost(today.usd, today.estimated > 0) : "—",
              note: today ? `${today.tasks} ${today.tasks === 1 ? "Aufgabe" : "Aufgaben"}` : "",
            },
            {
              label: `${days} Tage`,
              value: week ? fmtCost(week.usd, week.estimated > 0) : "—",
              note: week ? `${week.tasks} Aufgaben · ${fmtTokens(week.calls)} LLM-Calls` : "",
            },
            {
              label: "Ø pro Aufgabe",
              value: average === null ? "—" : fmtCost(average, Boolean(week && week.estimated)),
              note: week && week.unpriced ? `${week.unpriced}× Preis fehlt` : "alle Aufgaben mit Preis",
            },
            {
              label: "Ø pro Spielstunde",
              value: week ? perHour(week) : "—",
              note: week ? `${Math.round(week.playSeconds / 60)} min Agent-Laufzeit` : "",
            },
          ].map((tile) => (
            <div key={tile.label} className="rounded-[8px] border border-line bg-surface px-3 py-2.5">
              <p className="text-[11.5px] text-muted">{tile.label}</p>
              <p className="mono mt-1 text-[17px] font-medium tabular-nums">{tile.value}</p>
              {tile.note ? <p className="mt-0.5 text-[10.5px] text-muted">{tile.note}</p> : null}
            </div>
          ))}
        </div>

        {skills || data?.price.unpriced ? (
          <div className="flex flex-wrap items-center gap-1.5">
            {skills ? <Badge tone="neutral">{skills} Skill-Läufe ohne LLM</Badge> : null}
            {data?.price.unpriced ? <Badge tone="warn">{data.price.unpriced}× ohne Preis</Badge> : null}
          </div>
        ) : null}

        <div className="min-w-0">
          <Table>
            <THead>
              <TR>
                <TH>Zeit</TH>
                <TH>Aufgabe</TH>
                <TH>Rolle</TH>
                <TH align="right">Tokens ein</TH>
                <TH align="right">Cache</TH>
                <TH align="right">Tokens aus</TH>
                <TH align="right">USD</TH>
                <TH align="right">Dauer</TH>
              </TR>
            </THead>
            <TBody>
              {recent.map((task) => (
                <TR key={task.taskId}>
                  <TD className="mono whitespace-nowrap tabular-nums">{when(task.started)}</TD>
                  <TD className="max-w-[260px] font-medium">
                    <span className="block truncate" title={task.task}>
                      {task.task}
                    </span>
                  </TD>
                  <TD className="text-muted">{task.role ?? "—"}</TD>
                  <TD align="right" className="mono tabular-nums">{fmtTokens(task.prompt)}</TD>
                  <TD align="right" className="mono tabular-nums">{fmtTokens(task.cacheHit)}</TD>
                  <TD align="right" className="mono tabular-nums">{fmtTokens(task.completion)}</TD>
                  <TD align="right" className="mono tabular-nums">{fmtCost(task.usd, task.estimated)}</TD>
                  <TD align="right" className="mono tabular-nums">{(task.durationMs / 1000).toFixed(0)} s</TD>
                </TR>
              ))}
            </TBody>
          </Table>
          {recent.length === 0 ? (
            <p className="py-6 text-center text-[12px] text-muted">
              {data ? "Keine Telemetrie im Zeitfenster — noch keine Aufgabe gelaufen?" : "lädt…"}
            </p>
          ) : null}
        </div>

        <p className="flex flex-wrap items-center gap-1.5 text-[11.5px] text-muted">
          <Coins size={12} strokeWidth={1.6} className="flex-none" /> Quelle: <span className="mono">telemetry/usage.jsonl</span> des Mods
          (Token und USD je Aufgabe). Fehlt ein Preis in <span className="mono">llm.price</span>, steht dort
          „Preis fehlt“ statt 0; geschätzte Werte tragen „≈“.
        </p>
      </CardBody>
    </Card>
  );
}
