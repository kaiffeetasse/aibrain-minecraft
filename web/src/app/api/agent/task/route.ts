import { connection } from "next/server";

import { clientApi, pidAlive, queueTask, resolveRun, startTaskProcess } from "@/lib/agent-run";
import { appendAudit, shortIp } from "@/lib/audit";
import { guard } from "@/lib/guard";
import { clientIp } from "@/lib/ratelimit";

function noStore(body: unknown, status = 200) {
  return Response.json(body, { status, headers: { "cache-control": "no-store" } });
}

/**
 * Schickt eine Aufgabe an den laufenden Client: startet `scripts/connector_agent.py`
 * gegen die lokale Client-API und schreibt jede Ausgabezeile in die Aufgaben-Datei.
 * Die Chat-Seite liest sie über `/api/agent/status` — ein Kanal, keine zweite SSE-Leitung.
 */
export async function POST(request: Request) {
  const denied = guard(request, "task", { route: "/api/agent/task", action: "agent.task", audit: true });
  if (denied) return denied;
  await connection();

  const body = (await request.json().catch(() => ({}))) as { task?: string };
  const text = (body.task ?? "").replace(/\s+/g, " ").trim().slice(0, 500);
  if (!text) return noStore({ ok: false, error: "task_required", detail: "Sag mir, was ich tun soll." }, 400);

  const run = resolveRun();
  if (!run || !pidAlive(run.pid)) {
    return noStore({ ok: false, error: "client_not_running", detail: "Der Client läuft nicht mehr. Bitte neu starten." }, 409);
  }
  const connectionInfo = await clientApi(run.port, "/connection");
  const inPlay = connectionInfo?.phase === "PLAY";
  const busy = Boolean(run.task && pidAlive(run.task.pid));

  // UX-4: Statt „belegt" zu antworten, nehmen wir die Aufgabe mit. Der
  // Web-Prozess startet sie, sobald der Client im Spiel und der Agent frei ist
  // (`pumpQueue`) — der Text geht nicht verloren, auch nicht beim Schließen
  // des Tabs (der Lauf steht in client-run.json, nicht in der Seite).
  if (!inPlay || busy) {
    const queued = queueTask(text);
    if ("error" in queued) {
      const full = queued.error === "queue_full";
      return noStore(
        {
          ok: false,
          error: full ? "queue_full" : "client_not_running",
          detail: full
            ? "Die Warteschlange ist voll (5 Aufgaben). Warte, bis eine erledigt ist."
            : "Der Client läuft nicht mehr. Bitte neu starten.",
        },
        409,
      );
    }
    appendAudit({
      actor: "operator",
      action: "agent.task",
      route: "/api/agent/task",
      outcome: "queued",
      status: 202,
      target: run.server,
      ip: shortIp(clientIp(request)),
      detail: `${queued.position}: ${text}`,
    });
    return noStore(
      {
        ok: true,
        queued: true,
        position: queued.position,
        task: text,
        detail: "Ich nehme sie mir vor, sobald die letzte Aufgabe fertig ist.",
      },
      202,
    );
  }

  const pid = startTaskProcess(run, text);
  if (!pid) {
    return noStore({ ok: false, error: "task_spawn_failed", detail: "Ich konnte die Aufgabe nicht starten. Bitte noch einmal versuchen." }, 500);
  }

  appendAudit({
    actor: "operator",
    action: "agent.task",
    route: "/api/agent/task",
    outcome: "ok",
    status: 200,
    target: run.server,
    ip: shortIp(clientIp(request)),
    detail: text,
  });

  return noStore({ ok: true, pid, task: text });
}
