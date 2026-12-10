import { connection } from "next/server";

import { clientApi, pidAlive, readRun, startTaskProcess } from "@/lib/agent-run";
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

  const run = readRun();
  if (!run || !pidAlive(run.pid)) {
    return noStore({ ok: false, error: "client_not_running", detail: "Der Client läuft nicht mehr. Bitte neu starten." }, 409);
  }
  const connectionInfo = await clientApi(run.port, "/connection");
  if (connectionInfo?.phase !== "PLAY") {
    return noStore(
      { ok: false, error: "not_connected", detail: "Der Client ist noch nicht auf dem Server. Einen Moment — die Aufgabe bleibt stehen." },
      409,
    );
  }
  if (run.task && pidAlive(run.task.pid)) {
    return noStore({ ok: false, error: "task_running", detail: "Ich arbeite noch an der letzten Aufgabe." }, 409);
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
