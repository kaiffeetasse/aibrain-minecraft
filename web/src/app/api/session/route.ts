import { getAccount } from "@/lib/accounts";
import { requireAuth } from "@/lib/auth";
import { completeTask, hostAllowed, quotaState, refundStart, runtimeCapMs, startTask } from "@/lib/quota";
import { type RconTarget, rconWith } from "@/lib/rcon";
import { type Session, clearSession, getSession, publicSession, putSession } from "@/lib/session";
import { HOST_PATTERN, TargetError, validateTarget } from "@/lib/targets";

/**
 * Session API for the prototype "join my server" flow.
 *
 * Only a small, fixed command set is forwarded: the browser never gets raw
 * RCON. The RCON password lives in process memory for at most two hours.
 */

const ALLOWED_PORT_MIN = 1024;
const ALLOWED_PORT_MAX = 65535;
const BOT_NAME = /^[A-Za-z0-9_]{3,16}$/;

function noStore(body: unknown, status = 200) {
  return Response.json(body, { status, headers: { "cache-control": "no-store" } });
}

function accountId(request: Request): string {
  return (request.headers.get("x-aibrain-account") ?? "local").trim() || "local";
}

/**
 * Every agent start goes through the entitlement gate (BIZ-1): check and
 * decrement happen atomically before RCON, a rejected start consumes nothing.
 * Free-tier runs also get a hard stop timer, so "max. Laufzeit" is real.
 */
async function runAccounted(
  request: Request,
  session: Session,
  target: RconTarget,
  input: { source: "task" | "skill"; task: string; command: string },
) {
  const id = accountId(request);
  let started: ReturnType<typeof startTask>;
  try {
    started = startTask(id, { source: input.source, task: input.task });
  } catch (error) {
    return noStore({ ok: false, error: "unknown_account", detail: error instanceof Error ? error.message : String(error) }, 404);
  }
  if (!started.ok) {
    return noStore({ ok: false, error: started.code, detail: started.detail, quota: started.quota }, 429);
  }

  const timer = setTimeout(() => {
    void rconWith(target, "aibrain stop").catch(() => undefined);
  }, runtimeCapMs(started.account.tier));
  timer.unref?.();

  const startedAt = Date.now();
  try {
    const output = await rconWith(target, input.command, 15000);
    clearTimeout(timer);
    if (/busy|konnte die Aufgabe nicht starten/i.test(output)) {
      const account = refundStart(id, started.usage, output.slice(0, 200));
      return noStore({ ok: false, error: "task_rejected", detail: output, quota: quotaState(account) }, 409);
    }
    completeTask(started.usage, /FAIL|error/i.test(output) ? "failed" : "ok", Date.now() - startedAt);
    return noStore({
      ok: true,
      output,
      quota: started.quota,
      state: await snapshot(session.host, session.port, session.password, session.bot),
    });
  } catch (error) {
    clearTimeout(timer);
    const account = refundStart(id, started.usage, error instanceof Error ? error.message : String(error));
    return noStore(
      { ok: false, error: "rcon_failed", detail: error instanceof Error ? error.message : String(error), quota: quotaState(account) },
      502,
    );
  }
}

async function snapshot(host: string, port: number, password: string, bot: string) {
  const target = { host, port, password };
  // Sequential: two RCON sockets in parallel produced interleaved answers on
  // the test server ("There are 1 ... AIBrain 'AIBrain' | ...").
  const players = await rconWith(target, "list").catch((error: Error) => `list failed: ${error.message}`);
  const status = await rconWith(target, "aibrain status").catch(
    (error: Error) => `status failed: ${error.message}`,
  );
  return { players, status, bot };
}

export async function GET(request: Request) {
  const denied = requireAuth(request);
  if (denied) return denied;

  const session = getSession();
  if (!session) {
    return noStore({ ok: true, session: null });
  }
  try {
    const state = await snapshot(session.host, session.port, session.password, session.bot);
    return noStore({ ok: true, session: publicSession(session), state });
  } catch (error) {
    return noStore(
      { ok: false, session: publicSession(session), error: error instanceof Error ? error.message : String(error) },
      502,
    );
  }
}

type Body = {
  action?: string;
  host?: string;
  port?: number;
  password?: string;
  bot?: string;
  task?: string;
  skill?: string;
  args?: Record<string, unknown>;
};

/** Deterministic skills the console may trigger directly (0 LLM calls). */
const ALLOWED_SKILLS = new Set(["gather_wood", "mine_resource", "obtain_item", "build_box", "guide_search"]);

export async function POST(request: Request) {
  const denied = requireAuth(request);
  if (denied) return denied;

  const body = (await request.json().catch(() => null)) as Body | null;
  const action = body?.action ?? "";

  if (action === "connect") {
    const host = (body?.host ?? "").trim();
    const port = Number(body?.port ?? 25575);
    const password = body?.password ?? "";
    const bot = (body?.bot ?? "AIBrain").trim();

    if (!host) return noStore({ ok: false, error: "host required" }, 400);
    if (!HOST_PATTERN.test(host)) {
      return noStore({ ok: false, error: "invalid_server" }, 400);
    }
    if (!Number.isInteger(port) || port < ALLOWED_PORT_MIN || port > ALLOWED_PORT_MAX) {
      return noStore({ ok: false, error: "port must be 1024-65535" }, 400);
    }
    if (!password) return noStore({ ok: false, error: "RCON password required" }, 400);
    if (!BOT_NAME.test(bot)) return noStore({ ok: false, error: "bot name: 3-16 letters, digits, _" }, 400);

    try {
      const account = getAccount(accountId(request));
      if (!hostAllowed(account, host)) {
        return noStore(
          {
            ok: false,
            error: "server_not_whitelisted",
            detail: `${account.tier} darf nur bestätigte Server verbinden. ${host} freischalten lassen.`,
          },
          403,
        );
      }
    } catch (error) {
      return noStore({ ok: false, error: "unknown_account", detail: error instanceof Error ? error.message : String(error) }, 404);
    }

    try {
      await validateTarget(host);
    } catch (error) {
      if (error instanceof TargetError && error.code === "target_not_allowed") {
        return noStore({ ok: false, error: "target_not_allowed", detail: error.message }, 403);
      }
      if (error instanceof TargetError && error.code === "invalid_target") {
        return noStore({ ok: false, error: "invalid_server", detail: error.message }, 400);
      }
      return noStore(
        { ok: false, error: "unreachable", detail: error instanceof Error ? error.message : String(error) },
        502,
      );
    }

    try {
      const players = await rconWith({ host, port, password }, "list");
      putSession({ host, port, password, bot });
      return noStore({ ok: true, session: publicSession(getSession()), state: { players } });
    } catch (error) {
      return noStore(
        { ok: false, error: `connect failed: ${error instanceof Error ? error.message : String(error)}` },
        502,
      );
    }
  }

  const session = getSession();
  if (!session) return noStore({ ok: false, error: "no session - connect first" }, 409);
  const target = { host: session.host, port: session.port, password: session.password };

  if (action === "spawn") {
    const output = await rconWith(target, "aibrain spawn");
    return noStore({ ok: true, output, state: await snapshot(session.host, session.port, session.password, session.bot) });
  }

  if (action === "task") {
    const task = (body?.task ?? "").trim();
    if (!task) return noStore({ ok: false, error: "task required" }, 400);
    if (task.length > 500 || /["\r\n]/.test(task)) {
      return noStore({ ok: false, error: "task: max 500 chars, no quotes or newlines" }, 400);
    }
    return runAccounted(request, session, target, {
      source: "task",
      task,
      command: `aibrain task "${task}"`,
    });
  }

  if (action === "skill") {
    const skill = (body?.skill ?? "").trim();
    const args = (body?.args ?? {}) as Record<string, unknown>;
    if (!ALLOWED_SKILLS.has(skill)) {
      return noStore({ ok: false, error: `skill not allowed: ${skill}` }, 400);
    }
    const payload = JSON.stringify(args);
    if (payload.length > 200) return noStore({ ok: false, error: "args too long" }, 400);
    return runAccounted(request, session, target, {
      source: "skill",
      task: `${skill} ${payload}`,
      command: `aibrain tool ${skill} ${payload}`,
    });
  }

  if (action === "remove") {
    const output = await rconWith(target, "aibrain remove");
    return noStore({ ok: true, output, state: await snapshot(session.host, session.port, session.password, session.bot) });
  }

  return noStore({ ok: false, error: `unknown action: ${action}` }, 400);
}

export async function DELETE(request: Request) {
  const denied = requireAuth(request);
  if (denied) return denied;
  clearSession();
  return noStore({ ok: true, session: null });
}
