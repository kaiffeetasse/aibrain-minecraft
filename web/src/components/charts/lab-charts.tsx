"use client";

import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import type { RunPoint, TaskRow } from "@/lib/insights";

const axis = { fontSize: 10.5, fill: "var(--muted-fg)" } as const;
const grid = "var(--line)";

/** Erfolgsquote je Aufgabe (0–100 %), Balkenfarbe nach Anteil. */
export function SuccessChart({ rows }: { rows: TaskRow[] }) {
  const data = rows.map((row) => ({
    id: row.id,
    quote: row.n ? Math.round(row.share * 100) : 0,
    passed: row.passed,
    n: row.n,
  }));
  return (
    <div className="h-[220px] w-full min-w-0">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} margin={{ top: 8, right: 8, bottom: 0, left: -18 }}>
          <CartesianGrid stroke={grid} vertical={false} />
          <XAxis dataKey="id" tick={axis} tickLine={false} axisLine={{ stroke: grid }} interval={0} angle={-18} textAnchor="end" height={54} />
          <YAxis domain={[0, 100]} tick={axis} tickLine={false} axisLine={false} unit=" %" width={48} />
          <Tooltip
            cursor={{ fill: "var(--surface-2)" }}
            contentStyle={{
              background: "var(--surface)",
              border: "1px solid var(--line)",
              borderRadius: 8,
              fontSize: 11.5,
              color: "var(--fg)",
            }}
            formatter={(value, _name, item) => {
              const point = item.payload as { passed?: number; n?: number } | undefined;
              return [`${value} %`, `${point?.passed ?? 0}/${point?.n ?? 0} bestanden`];
            }}
          />
          <Bar dataKey="quote" radius={[3, 3, 0, 0]} maxBarSize={26}>
            {data.map((entry) => (
              <Cell key={entry.id} fill={entry.quote >= 80 ? "var(--ok)" : entry.quote >= 50 ? "var(--warn)" : "var(--danger)"} />
            ))}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

/** Kosten je Lauf in USD, chronologisch; Punktfarbe = bestanden/fehlgeschlagen. */
export function CostChart({ points }: { points: RunPoint[] }) {
  const data = points.map((point) => ({
    label: `${point.id}·${point.ts.slice(5, 16).replace("T", " ")}`,
    usd: Number(point.usd.toFixed(5)),
    id: point.id,
    variant: point.variant,
    passed: point.passed,
  }));
  return (
    <div className="h-[220px] w-full min-w-0">
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={data} margin={{ top: 8, right: 10, bottom: 0, left: -12 }}>
          <CartesianGrid stroke={grid} vertical={false} />
          <XAxis dataKey="label" tick={false} tickLine={false} axisLine={{ stroke: grid }} height={10} />
          <YAxis tick={axis} tickLine={false} axisLine={false} width={56} />
          <Tooltip
            contentStyle={{
              background: "var(--surface)",
              border: "1px solid var(--line)",
              borderRadius: 8,
              fontSize: 11.5,
              color: "var(--fg)",
            }}
            formatter={(value) => [`$${Number(value).toFixed(5)}`, "LLM-Kosten"]}
            labelFormatter={(label) => String(label).replace("·", " · ")}
          />
          <Line
            type="monotone"
            dataKey="usd"
            stroke="var(--accent)"
            strokeWidth={1.6}
            dot={(props) => {
              const { cx, cy, payload, index } = props as { cx: number; cy: number; payload: { passed: boolean }; index: number };
              return (
                <circle
                  key={index}
                  cx={cx}
                  cy={cy}
                  r={2.4}
                  fill={payload.passed ? "var(--ok)" : "var(--danger)"}
                  stroke="none"
                />
              );
            }}
            isAnimationActive={false}
          />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
