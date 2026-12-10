import { connection } from "next/server";

import { clientApi, pidAlive, readRun, readTaskLog, startTaskProcess } from "@/lib/agent-run";
import { identityProbe } from "@/lib/auth";
import { guardRead } from "@/lib/guard";

function noStore(body: unknown, status = 200) {
  return Response.json(body, { status, headers: { "cache-control": "no-store" } });
}

/**
 * Live-Zustand des Client-Agenten: lebt der Prozess, was meldet die lokale
 * Client-API, und was hat die Aufgabe bisher getan. Die Chat-Seite pollt das
 * alle 1,5 s — deshalb eine Route statt drei.
 */
export async function GET(request: Request) {
  // Anonym ist kein Fehler: der erste Ladevorgang der Startseite fragt den
  // Zustand ab, bevor jemand einen Zugangscode eingetippt hat.
  if (!identityProbe(request).signedIn) return noStore({ ok: true, signedIn: false, running: false });
  const denied = guardRead(request, "/api/agent/status", "agent.status");
  if (denied) return denied;
  await connection();

  const run = readRun();
  if (!run) return noStore({ ok: true, running: false });
  if (!pidAlive(run.pid)) {
    return noStore({ ok: true, running: false, exited: true, server: run.server, account: run.account });
  }

  const [state, connectionInfo] = await Promise.all([
    clientApi(run.port, "/state"),
    clientApi(run.port, "/connection"),
  ]);
  // Eine beim Start eingereihte Aufgabe beginnt, sobald der Client im Spiel ist.
  if (run.task?.status === "queued" && connectionInfo?.phase === "PLAY") {
    startTaskProcess(run, run.task.text);
    const again = readRun();
    if (again) run.task = again.task ?? run.task;
  }

  // Selbstheilung: eine Aufgabe, die beim Start eingereiht wurde, aber nie
  // lief (ältere Lauf-Datei, Neustart), startet sobald der Client im Spiel ist.
  let current = run;
  if (
    current.task?.status === "queued" &&
    connectionInfo?.phase === "PLAY" &&
    !pidAlive(current.task.pid)
  ) {
    const pid = startTaskProcess(current, current.task.text);
    current = readRun() ?? current;
    if (!pid && current.task) {
      current = { ...current, task: { ...current.task, status: "failed", finishedAt: Date.now() } };
    }
  }

  const requested = Number(new URL(request.url).searchParams.get("from") ?? "0");
  const first = current.task?.firstLine ?? 0;
  const from = Math.max(Number.isFinite(requested) ? requested : 0, first);
  const log = readTaskLog(from, 200);

  return noStore({
    ok: true,
    running: true,
    server: current.server,
    account: current.account,
    startedAt: current.startedAt,
    api: state !== null,
    connection: connectionInfo,
    state,
    task: current.task
      ? {
          text: current.task.text,
          status: current.task.status,
          active: pidAlive(current.task.pid),
          startedAt: current.task.startedAt ?? null,
        }
      : null,
    lines: log.lines,
    next: log.next,
  });
}
