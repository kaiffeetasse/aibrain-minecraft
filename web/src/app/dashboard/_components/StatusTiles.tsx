"use client";

import { Activity, Bot, Heart, MapPin, Utensils } from "lucide-react";

import { Card, CardBody } from "@/components/ui/card";
import type { LiveSnapshot } from "@/lib/live-hub";

const STATE_LABEL: Record<string, string> = {
  idle: "bereit",
  thinking: "denkt",
  acting: "handelt",
  busy: "beschäftigt",
  unknown: "unbekannt",
};

/** WEB-3 3c: the four tiles, fed by the live snapshot instead of two RCON calls. */
export function StatusTiles({ snapshot }: { snapshot: LiveSnapshot | null }) {
  const bot = snapshot?.bot ?? null;
  const agent = snapshot?.agent;
  const state = agent?.state ?? "unknown";
  const busy = state !== "idle" && state !== "unknown";
  const task = agent?.task ?? null;
  const stale = snapshot?.online === false;

  return (
    <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
      <Card>
        <CardBody>
          <p className="flex items-center gap-1.5 text-[11.5px] text-muted">
            <Activity size={12} strokeWidth={1.6} /> Agent
          </p>
          <p className={`mt-1.5 text-[19px] font-medium ${busy ? "text-accent" : ""}`} data-testid="tile-agent">
            {stale ? "offline" : (STATE_LABEL[state] ?? state)}
          </p>
          <p className="mono mt-0.5 truncate text-[11px] text-muted">{agent?.detail || "—"}</p>
        </CardBody>
      </Card>
      <Card>
        <CardBody>
          <p className="flex items-center gap-1.5 text-[11.5px] text-muted">
            <Heart size={12} strokeWidth={1.6} /> Leben
            <Utensils size={11} strokeWidth={1.6} className="ml-1" /> Hunger
          </p>
          <p className="mono mt-1.5 text-[19px] font-medium tabular-nums" data-testid="tile-health">
            {bot ? `${bot.health?.toFixed(0) ?? "?"} · ${bot.food ?? "?"}` : "—"}
          </p>
          <p className="mono mt-0.5 text-[11px] text-muted">{bot ? (bot.gamemode ?? "") : "kein Spieler"}</p>
        </CardBody>
      </Card>
      <Card>
        <CardBody>
          <p className="flex items-center gap-1.5 text-[11.5px] text-muted">
            <MapPin size={12} strokeWidth={1.6} /> Position
          </p>
          <p className="mono mt-1.5 text-[15px] font-medium tabular-nums" data-testid="tile-pos">
            {bot ? bot.pos.map((value) => value.toFixed(0)).join(" ") : "—"}
          </p>
          <p className="mono mt-0.5 text-[11px] text-muted">
            {bot ? bot.dimension.replace("minecraft:", "") : "—"}
          </p>
        </CardBody>
      </Card>
      <Card>
        <CardBody>
          <p className="flex items-center gap-1.5 text-[11.5px] text-muted">
            <Bot size={12} strokeWidth={1.6} /> Aufgabe
          </p>
          <p className="mt-1.5 truncate text-[13.5px] font-medium" data-testid="tile-task" title={task?.text ?? ""}>
            {task?.text || "keine"}
          </p>
          <p className="mono mt-0.5 truncate text-[11px] text-muted" data-testid="tile-step">
            {task ? `Schritt ${task.step}/${task.maxSteps}` : (agent?.lastResult?.slice(0, 60) ?? "—")}
          </p>
        </CardBody>
      </Card>
    </div>
  );
}
