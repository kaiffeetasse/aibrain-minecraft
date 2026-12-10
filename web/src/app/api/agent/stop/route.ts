import { connection } from "next/server";

import { appendTaskLog, clearRun, killGroup, pidAlive, readRun, writeRun } from "@/lib/agent-run";
import { appendAudit, shortIp } from "@/lib/audit";
import { guard } from "@/lib/guard";
import { clientIp } from "@/lib/ratelimit";

function noStore(body: unknown, status = 200) {
  return Response.json(body, { status, headers: { "cache-control": "no-store" } });
}

/**
 * Zwei Stopps, zwei Wirkungen: `task` beendet nur die laufende Aufgabe (Client
 * bleibt verbunden), `client` beendet den ganzen Client. Standard ist `client`,
 * damit ein Klick nie mehr stehen lässt, als er sagt.
 */
export async function POST(request: Request) {
  const denied = guard(request, "task", { route: "/api/agent/stop", action: "agent.stop", audit: true });
  if (denied) return denied;
  await connection();

  const body = (await request.json().catch(() => ({}))) as { target?: string };
  const target = body.target === "task" ? "task" : "client";
  const run = readRun();
  if (!run) return noStore({ ok: true, stopped: "none" });

  if (target === "task") {
    const task = run.task;
    if (task && typeof task.pid === "number" && pidAlive(task.pid)) {
      killGroup(task.pid, "SIGTERM");
      appendTaskLog(["[stop] Aufgabe gestoppt"]);
      writeRun({ ...run, task: { ...task, status: "done", pid: undefined, finishedAt: Date.now() } });
    }
    // „Stopp" heißt alles anhalten: ohne das würde die Warteschlange (UX-4)
    // in der nächsten Sekunde die nächste Aufgabe starten.
    const cleared = run.queue?.length ?? 0;
    if (cleared > 0) writeRun({ ...(readRun() ?? run), queue: [] });
    appendAudit({ actor: "operator", action: "agent.stop", route: "/api/agent/stop", outcome: "ok", status: 200, target: "task", ip: shortIp(clientIp(request)) });
    return noStore({ ok: true, stopped: "task", cleared });
  }

  if (pidAlive(run.pid)) {
    killGroup(run.pid, "SIGTERM");
    for (let waited = 0; waited < 24 && pidAlive(run.pid); waited += 1) {
      await new Promise((resolve) => setTimeout(resolve, 250));
    }
    if (pidAlive(run.pid)) killGroup(run.pid, "SIGKILL");
  }
  const taskPid = run.task?.pid;
  if (typeof taskPid === "number" && pidAlive(taskPid)) killGroup(taskPid, "SIGTERM");
  clearRun();
  appendAudit({ actor: "operator", action: "agent.stop", route: "/api/agent/stop", outcome: "ok", status: 200, target: `client ${run.server}`, ip: shortIp(clientIp(request)) });
  return noStore({ ok: true, stopped: "client" });
}
