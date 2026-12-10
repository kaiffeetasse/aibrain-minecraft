"use client";

import { useEffect, useRef } from "react";

import { Card, CardBody, CardHead } from "@/components/ui/card";
import { StatusDot } from "@/components/ui/badge";
import type { LiveEvent } from "@/lib/live-hub";

const LABEL: Record<string, string> = {
  task_started: "Aufgabe gestartet",
  tool_call: "Werkzeug",
  tool_result: "Ergebnis",
  task_finished: "Aufgabe fertig",
  bot_died: "Bot gestorben",
  queue_changed: "Warteschlange",
  chat_in: "Chat rein",
  chat_out: "Chat raus",
};

function clock(ts: number) {
  const date = new Date(ts);
  return date.toLocaleTimeString("de-DE", { hour12: false });
}

function detail(event: LiveEvent) {
  const data = event.data ?? {};
  if (event.type === "tool_call") {
    const args = typeof data.args === "string" ? data.args.replace(/\s+/g, " ") : "";
    return `${String(data.name ?? "")} ${args}`.trim().slice(0, 120);
  }
  if (event.type === "tool_result") {
    const text = typeof data.text === "string" ? data.text : "";
    return `${data.ok === false ? "fehlgeschlagen · " : ""}${text.replace(/\s+/g, " ")}`.slice(0, 120);
  }
  if (event.type === "task_finished") {
    const summary = typeof data.summary === "string" ? data.summary : "";
    return `${data.ok === false ? "FAIL · " : "OK · "}${summary}`.slice(0, 140);
  }
  if (event.type === "task_started") return String(data.text ?? "").slice(0, 140);
  if (event.type === "bot_died") return String(data.message ?? "").slice(0, 140);
  return "";
}

/** WEB-3 3c: what the agent does, as it does it — the loud line gets the marker. */
export function EventFeed({ events }: { events: LiveEvent[] }) {
  const box = useRef<HTMLDivElement | null>(null);
  const last = events[events.length - 1]?.seq;

  useEffect(() => {
    const node = box.current;
    if (node) node.scrollTop = node.scrollHeight;
  }, [last]);

  return (
    <Card>
      <CardHead title="Was er tut" hint="Ereignisse aus dem Mod, neueste unten" />
      <CardBody className="p-0">
        <div ref={box} className="max-h-[260px] overflow-y-auto px-4 py-2">
          {events.length === 0 ? (
            <p className="py-4 text-center text-[12px] text-muted">
              Noch keine Ereignisse in dieser Verbindung — der Agent ist still.
            </p>
          ) : null}
          {events.map((event, index) => (
            <div key={event.seq} className="flex items-baseline gap-2 border-b border-line py-1.5 last:border-b-0" data-testid="event-row">
              <StatusDot state={index === events.length - 1 ? "live" : event.type === "tool_result" && event.data?.ok === false ? "warn" : "ok"} />
              <span className="mono flex-none text-[10.5px] text-muted">{clock(event.ts)}</span>
              <span className="flex-none text-[10.5px] uppercase tracking-[0.06em] text-muted">
                {LABEL[event.type] ?? event.type}
              </span>
              <span className="mono min-w-0 truncate text-[11px]">{detail(event)}</span>
            </div>
          ))}
        </div>
      </CardBody>
    </Card>
  );
}
