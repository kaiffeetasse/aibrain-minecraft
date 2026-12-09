"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { FlaskConical, RefreshCw } from "lucide-react";

import { CostsPanel } from "@/components/costs-panel";
import { CostChart, SuccessChart } from "@/components/charts/lab-charts";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardBody, CardHead } from "@/components/ui/card";
import { Segmented } from "@/components/ui/segmented";
import { Table, TBody, TD, TH, THead, TR } from "@/components/ui/table";
import { describeError } from "@/lib/error-text";
import { fmtUsd, median, type RunPoint, type TaskRow } from "@/lib/insights";

type Insights = {
  ok: boolean;
  variant: string;
  variants: string[];
  source: string;
  rows: TaskRow[];
  series: RunPoint[];
  error?: string;
  detail?: string;
};

function pct(share: number): string {
  return `${Math.round(share * 100)} %`;
}

export default function RunsPage() {
  const [data, setData] = useState<Insights | null>(null);
  const [variant, setVariant] = useState("A");
  const [notice, setNotice] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [updatedAt, setUpdatedAt] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setNotice(null);
    try {
      const response = await fetch(`/api/insights?variant=${encodeURIComponent(variant)}`, {
        cache: "no-store",
        headers: {},
      });
      const answer = (await response.json()) as Insights;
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
  }, [variant]);

  useEffect(() => {
    const first = setTimeout(() => void load(), 0);
    return () => clearTimeout(first);
  }, [load]);

  const rows = data?.rows ?? [];
  const totalRuns = rows.reduce((sum, row) => sum + row.n, 0);
  const totalPassed = rows.reduce((sum, row) => sum + row.passed, 0);
  const medianUsd = rows.length ? median(rows.map((row) => row.usd)) : 0;

  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="eyebrow">Labor</p>
          <h2 className="mt-1 text-[19px] font-semibold tracking-[-0.01em]">Läufe und Kosten</h2>
          <p className="mt-1 max-w-2xl text-[12.5px] text-muted">
            Dieselben Zahlen wie <span className="mono">scripts/bench.py --report</span>: Erfolgsquote mit 95-%-Wilson-Intervall,
            Median-Kosten je Aufgabe. INFRA-Läufe sind ausgeschlossen. Darunter die echten Kosten aller Aufgaben aus der Telemetrie.
          </p>
        </div>
        <div className="flex items-center gap-2">
          {data?.variants.length ? (
            <Segmented label="Variante" value={variant} options={data.variants} onChange={setVariant} />
          ) : null}
          <Button variant="secondary" size="sm" onClick={() => void load()} disabled={loading}>
            <RefreshCw size={13} strokeWidth={1.8} className={loading ? "animate-spin" : ""} /> Neu laden
          </Button>
        </div>
      </div>

      {notice ? (
        <p className="border-l-2 border-accent bg-surface px-3 py-2 text-[12.5px] text-fg" role="status">
          {notice}
        </p>
      ) : null}

      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        {[
          { label: "Aufgaben", value: String(rows.length) },
          { label: "Läufe", value: String(totalRuns) },
          { label: "Bestanden", value: totalRuns ? `${Math.round((totalPassed / totalRuns) * 100)} %` : "—" },
          { label: "Median-Kosten", value: rows.length ? `$${fmtUsd(medianUsd)}` : "—" },
        ].map((tile) => (
          <Card key={tile.label}>
            <CardBody>
              <p className="text-[11.5px] text-muted">{tile.label}</p>
              <p className="mono mt-1.5 text-[19px] font-medium tabular-nums">{tile.value}</p>
            </CardBody>
          </Card>
        ))}
      </div>

      <div className="grid grid-cols-1 gap-4 xl:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
        <Card>
          <CardHead title="Erfolgsquote je Aufgabe" hint="Anteil bestandener Läufe, Variante als Filter oben" />
          <CardBody className="min-w-0">
            {rows.length ? <SuccessChart rows={rows} /> : <p className="py-10 text-center text-[12px] text-muted">Keine Läufe für diese Variante.</p>}
          </CardBody>
        </Card>
        <Card>
          <CardHead
            title="Kosten je Lauf"
            hint="USD aus der Telemetrie; Punkt grün = bestanden, rot = fehlgeschlagen"
          />
          <CardBody className="min-w-0">
            {data?.series.length ? (
              <CostChart points={data.series} />
            ) : (
              <p className="py-10 text-center text-[12px] text-muted">Noch keine Telemetrie in den Läufen.</p>
            )}
          </CardBody>
        </Card>
      </div>

      <CostsPanel days={7} />

      <Card>
        <CardHead
          title="Aufgaben"
          hint={data ? `${data.source} · Stand ${updatedAt ?? "—"}` : "lädt…"}
          action={<Badge tone="neutral">Variante {variant}</Badge>}
        />
        <CardBody>
          <Table>
            <THead>
              <TR>
                <TH>Aufgabe</TH>
                <TH align="right">n</TH>
                <TH align="right">Erfolg (95 % Wilson)</TH>
                <TH align="right">Calls</TH>
                <TH align="right">Tokens</TH>
                <TH align="right">USD</TH>
                <TH align="right">Dauer</TH>
              </TR>
            </THead>
            <TBody>
              {rows.map((row) => (
                <TR key={row.id}>
                  <TD className="font-medium">
                    {row.id}
                    {row.infra ? <span className="ml-1.5 text-[10.5px] text-muted">+{row.infra} INFRA</span> : null}
                  </TD>
                  <TD align="right" className="mono tabular-nums">{row.n}</TD>
                  <TD align="right" className="mono tabular-nums">
                    {row.n ? (
                      <>
                        {row.passed}/{row.n} ({pct(row.share)} [{Math.round(row.low * 100)}–{Math.round(row.high * 100)}])
                      </>
                    ) : (
                      "—"
                    )}
                  </TD>
                  <TD align="right" className="mono tabular-nums">{row.n ? row.calls : "—"}</TD>
                  <TD align="right" className="mono tabular-nums">{row.n ? row.tokens : "—"}</TD>
                  <TD align="right" className="mono tabular-nums">{row.n ? fmtUsd(row.usd) : "—"}</TD>
                  <TD align="right" className="mono tabular-nums">{row.n ? `${row.durationS.toFixed(0)} s` : "—"}</TD>
                </TR>
              ))}
            </TBody>
          </Table>
          {rows.length === 0 ? (
            <p className="py-8 text-center text-[12px] text-muted">
              Noch keine Laborläufe. <Link href="/connect" className="text-accent underline-offset-2 hover:underline">Konsole öffnen</Link>.
            </p>
          ) : null}
        </CardBody>
      </Card>

      <p className="flex items-center gap-1.5 text-[11.5px] text-muted">
        <FlaskConical size={12} strokeWidth={1.6} /> Die Quelle ist <span className="mono">state/runs.jsonl</span>; neue Läufe
        erscheinen nach „Neu laden“.
      </p>
    </div>
  );
}
