import { getAccount } from "@/lib/accounts";
import { appendAudit, redact, shortIp } from "@/lib/audit";
import { clearedSessionCookie, identityProbe, issueSession, roleForToken, sessionCookie as authCookie } from "@/lib/auth";
import { guard, throttle } from "@/lib/guard";
import { clientIp, type LimitClass } from "@/lib/ratelimit";
import { completeTask, hostAllowed, quotaState, refundStart, roleGate, runtimeCapMs, startTask } from "@/lib/quota";
import { type RconTarget, rconBatch, rconWith, targetKey } from "@/lib/rcon";
import { ALLROUNDER, roleAllowsSkill, roleById, loadRoles } from "@/lib/roles";
import { MAX_SESSIONS, type Session, clearSession, getSession, newSessionId, publicSession, putSession, sessionCount, setSessionRole } from "@/lib/session";
import { clearedCookie, sessionCookie, sessionIdFrom } from "@/lib/session-id";
import { closesTask, outcomeOf, parseTelemetry, peekPending, setPending, takePending, taskIdFromOutput, telemetryDetail } from "@/lib/ledger";
import { RconBusy } from "@/lib/rcon-lock";
import { createSnapshotStore } from "@/lib/snapshot-cache";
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

function noStore(body: unknown, status = 200, extra: Record<string, string> = {}) {
  return Response.json(body, { status, headers: { "cache-control": "no-store", ...extra } });
}

function accountId(request: Request): string {
  return (request.headers.get("x-aibrain-account") ?? "local").trim() || "local";
}

/**
 * BIZ-2: the role is applied in the execution path, right before the start.
 * If the mod does not confirm `ROLE <id>`, the task is rejected instead of
 * running with the all-rounder tool set while the UI shows a specialist.
 */
async function applyRole(target: RconTarget, role: string | null): Promise<string | null> {
  if (!role) return null;
  try {
    const output = await rconWith(target, `aibrain role ${role}`, 15000);
    return new RegExp(`^ROLE ${role}\\b`).test(output.trim()) ? null : output.trim().slice(0, 200);
  } catch (error) {
    return error instanceof Error ? error.message : String(error);
  }
}

/** Klartext names for the role-ownership messages ("Holzfäller", not "lumberjack"). */
async function roleNames(): Promise<(id: string) => string> {
  const roles = await loadRoles();
  const byId = new Map(roles.map((role) => [role.id, role.displayName]));
  return (id) => byId.get(id) ?? (id === "allrounder" ? "Alleskönner" : id);
}

/**
 * Every agent start goes through the entitlement gate (BIZ-1): role ownership
 * and the quota check run before RCON, a rejected start consumes nothing and
 * never switches the bot's role. Free-tier runs also get a hard stop timer, so
 * "max. Laufzeit" is real.
 */
async function runAccounted(
  request: Request,
  session: Session,
  target: RconTarget,
  sid: string,
  input: { source: "task" | "skill"; task: string; command: string },
) {
  const id = accountId(request);
  let account: ReturnType<typeof getAccount>;
  try {
    account = getAccount(id);
  } catch (error) {
    return noStore({ ok: false, error: "unknown_account", detail: error instanceof Error ? error.message : String(error) }, 404);
  }
  const gate = roleGate(account, session.role, new Date(), await roleNames());
  if (!gate.ok) {
    return noStore({ ok: false, error: gate.code, detail: gate.detail, quota: gate.quota }, 403);
  }

  const roleProblem = await applyRole(target, gate.role);
  if (roleProblem) {
    return noStore({ ok: false, error: "role_rejected", detail: roleProblem }, 409);
  }

  let started: ReturnType<typeof startTask>;
  try {
    started = startTask(id, { source: input.source, task: input.task, role: gate.role });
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
    // BIZ-1 AC5: a task is only dispatched here — the LLM loop keeps running.
    // Closing the ledger now would book a success and a 74 ms duration for a
    // run that has not started yet, so the finish line is written by the next
    // status poll once `aibrain usage` shows this task id.
    const taskId = input.source === "task" ? taskIdFromOutput(output) : null;
    if (taskId) {
      setPending(sid, { usage: started.usage, startedAt, taskId });
    } else {
      completeTask(started.usage, /FAIL|error/i.test(output) ? "failed" : "ok", Date.now() - startedAt);
    }
    return noStore({
      ok: true,
      output,
      quota: started.quota,
      state: await snapshot(session.host, session.port, session.password, session.bot),
    });
  } catch (error) {
    clearTimeout(timer);
    const account = refundStart(id, started.usage, error instanceof Error ? error.message : String(error));
    // UX-7: plain language instead of raw socket text, and a busy server is
    // not a broken one — it gets 503 (retry) rather than 502 (gateway).
    const busy = error instanceof RconBusy;
    return noStore(
      {
        ok: false,
        error: busy ? "rcon_busy" : "rcon_failed",
        detail: busy
          ? "Der Server beantwortet gerade eine andere Anfrage. Bitte gleich noch einmal."
          : "Der Server hat auf die RCON-Anfrage nicht geantwortet. Passwort und RCON-Port prüfen.",
        quota: quotaState(account),
      },
      busy ? 503 : 502,
    );
  }
}

/**
 * BIZ-1 AC5: close the open ledger line as soon as the mod's telemetry tells us
 * how the run really ended. Reads one RCON line per poll, only while a task is
 * open. No match after 15 min → `unknown`, never an invented success.
 */
async function closePending(target: RconTarget, sid: string) {
  const entry = peekPending(sid);
  if (!entry) return;
  const age = Date.now() - entry.startedAt;
  if (age < 1200) return;
  let raw = "";
  try {
    raw = await rconWith(target, "aibrain usage", 8000);
  } catch {
    return;
  }
  const telemetry = parseTelemetry(raw);
  if (closesTask(entry, telemetry)) {
    takePending(sid);
    completeTask(entry.usage, outcomeOf(telemetry), telemetry.durationMs, telemetryDetail(telemetry), {
      taskId: telemetry.taskId,
      llmUsd: telemetry.usd,
      llmCalls: telemetry.calls,
    });
    return;
  }
  if (age > 15 * 60_000) {
    takePending(sid);
    completeTask(entry.usage, "unknown", age, "kein Telemetrie-Eintrag nach 15 min", { taskId: entry.taskId });
  }
}

/**
 * UX-7: the state of one server, at most once per second and never from two
 * sockets at a time. The old version opened seven RCON connections per call;
 * a burst of callers made vanilla RCON answer the wrong client (duplicated
 * output, empty answers) and the route reported 502. One batched connection
 * plus a short cache keeps a burst at one round of commands.
 */
const snapshotStore = createSnapshotStore<Awaited<ReturnType<typeof loadSnapshot>>>();

function snapshot(host: string, port: number, password: string, bot: string) {
  const target = { host, port, password };
  return snapshotStore.get(`${targetKey(target)}:${bot}`, () => loadSnapshot(target, bot));
}

async function loadSnapshot(target: RconTarget, bot: string) {
  const failed = (what: string, error: unknown) => `${what} failed: ${error instanceof Error ? error.message : String(error)}`;

  let players = "";
  let status = "";
  let agent = "";
  let role = "";
  let liveRaw = "";
  try {
    // Sequential answers on one authenticated socket (see rconBatch): the game
    // server's command queue is not safe for concurrent connections.
    [players, status, agent, role, liveRaw] = await rconBatch(
      target,
      ["list", "aibrain status", "aibrain agent", "aibrain role", "aibrain live"],
      6000,
    );
  } catch (error) {
    // A dead bot must not take the whole console answer down: report one
    // readable line per field instead of a 502.
    const message = failed("rcon", error);
    return { players: message, status: message, agent: message, role: message, bot, live: null, events: [] };
  }
  let live: unknown = null;
  try {
    live = JSON.parse(liveRaw);
  } catch {
    live = null;
  }
  const seq = Number((live as { eventSeq?: number } | null)?.eventSeq ?? 0);
  const since = Math.max(0, seq - 80);
  let eventsRaw = "";
  try {
    [eventsRaw] = await rconBatch(target, [`aibrain events ${since} 80`], 6000);
  } catch (error) {
    eventsRaw = failed("events", error);
  }
  let events: unknown[] = [];
  try {
    const parsed = JSON.parse(eventsRaw) as { events?: unknown[] };
    events = Array.isArray(parsed.events) ? parsed.events : [];
  } catch {
    events = [];
  }
  return { players, status, agent, role, bot, live, events };
}

export async function GET(request: Request) {
  // WEB-8: this is the identity probe the entry page runs before anyone signs
  // in. Anonymous is a normal state, not a failure — answer it with 200 so a
  // first visit does not paint 401s into the console. A session is bound to the
  // browser's sid cookie, so an anonymous caller has nothing to see here.
  const limited = throttle(request, "read", { route: "/api/session", action: "session.read" });
  if (limited) return limited;
  const me = identityProbe(request);
  if (!me.signedIn) {
    return noStore({ ok: true, signedIn: false, configured: me.configured, session: null });
  }

  const sid = sessionIdFrom(request);
  const session = getSession(sid);
  if (!sid || !session) {
    return noStore({ ok: true, signedIn: true, session: null });
  }
  try {
    await closePending({ host: session.host, port: session.port, password: session.password }, sid);
    const state = await snapshot(session.host, session.port, session.password, session.bot);
    return noStore({ ok: true, signedIn: true, session: publicSession(session), state });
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
  preset?: boolean;
  bot?: string;
  role?: string;
  task?: string;
  skill?: string;
  token?: string;
  args?: Record<string, unknown>;
  op?: string;
  mode?: string;
};

/** Deterministic skills the console may trigger directly (0 LLM calls). */
const ALLOWED_SKILLS = new Set(["gather_wood", "mine_resource", "obtain_item", "build_box", "guide_search"]);

/** Which WEB-5 bucket an action falls into: creating an RCON session, an
 * agent run (costs an LLM run), or a plain console command. */
const ACTION_CLASS: Record<string, LimitClass> = {
  connect: "auth",
  task: "task",
  skill: "task",
  spawn: "command",
  role: "command",
  stop: "command",
  guard: "command",
  remove: "command",
};

/** Every successful steering action leaves one line; denials come from guard(). */
function auditOk(request: Request, action: string, target?: string): void {
  appendAudit({
    actor: "operator",
    action,
    route: "/api/session",
    outcome: "ok",
    status: 200,
    ip: shortIp(clientIp(request)),
    ...(target ? { target: redact(target) } : {}),
  });
}

export async function POST(request: Request) {
  const body = (await request.json().catch(() => null)) as Body | null;
  const action = body?.action ?? "";

  /**
   * WEB-5 AC3: exchange the access code for an HttpOnly cookie once. The code
   * itself never reaches the browser again; the cookie is stateless (HMAC) and
   * expires after 12 hours. Rate-limited like a login, and it 401s clearly.
   */
  if (action === "login" || action === "logout") {
    const limited = throttle(request, "auth", { route: "/api/session", action: "session.login" });
    if (limited) return limited;

    if (action === "logout") {
      const response = noStore({ ok: true }, 200);
      response.headers.append("set-cookie", clearedSessionCookie(request));
      appendAudit({ actor: "operator", action: "session.logout", route: "/api/session", outcome: "ok", status: 200, ip: shortIp(clientIp(request)) });
      return response;
    }

    const token = (body?.token ?? request.headers.get("x-aibrain-token") ?? "").trim();
    const role = roleForToken(token);
    if (!role) {
      appendAudit({ actor: "unauthenticated", action: "session.login", route: "/api/session", outcome: "denied", status: 401, error: "unauthorized", ip: shortIp(clientIp(request)) });
      return noStore({ ok: false, error: "unauthorized", detail: "Zugangscode fehlt oder ist falsch." }, 401);
    }
    const value = issueSession(role);
    if (!value) {
      return noStore(
        { ok: false, error: "session_secret_missing", detail: "Server: AIBRAIN_SESSION_SECRET setzen, sonst gibt es keine Anmeldung per Cookie." },
        503,
      );
    }
    appendAudit({ actor: role, action: "session.login", route: "/api/session", outcome: "ok", status: 204, ip: shortIp(clientIp(request)) });
    return new Response(null, {
      status: 204,
      headers: { "set-cookie": authCookie(value, request), "cache-control": "no-store" },
    });
  }

  const denied = guard(request, ACTION_CLASS[action] ?? "read", {
    route: "/api/session",
    action: action === "connect" ? "session.create" : `session.${action || "unknown"}`,
    audit: true,
  });
  if (denied) return denied;

  if (action === "connect") {
    let host = (body?.host ?? "").trim();
    let port = Number(body?.port ?? 25575);
    let password = body?.password ?? "";
    // Unser eigener Server: Zugang liegt in der Umgebung, das Passwort wird nie
    // an den Browser gegeben. `preset: true` verbindet ohne Passworteingabe.
    if (body?.preset === true) {
      const presetHost = (process.env.AIBRAIN_DEFAULT_RCON_HOST ?? "").trim();
      const presetPort = Number((process.env.AIBRAIN_DEFAULT_RCON_PORT ?? "").trim() || 25575);
      const presetPassword = (process.env.AIBRAIN_DEFAULT_RCON_PASSWORD ?? "").trim();
      if (!presetHost || !presetPassword) {
        return noStore({ ok: false, error: "preset_unavailable" }, 400);
      }
      host = presetHost;
      port = presetPort;
      password = presetPassword;
    }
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
    // `allrounder` ist der Anzeige-Default der Konsole (siehe /api/roles), kein
    // Preset auf der Platte: als "keine Rolle" behandeln, sonst 400.
    const requestedRole = (body?.role ?? "").trim() || null;
    const role = requestedRole === ALLROUNDER ? null : requestedRole;
    if (role && !(await roleById(role))) {
      const known = (await loadRoles()).map((preset) => preset.id);
      return noStore({ ok: false, error: "unknown_role", detail: `role '${role}' unbekannt (${known.join(", ")})` }, 400);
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

    let effectiveRole = role;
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
      const gate = roleGate(account, role, new Date(), await roleNames());
      if (!gate.ok) {
        return noStore({ ok: false, error: gate.code, detail: gate.detail, quota: gate.quota }, 403);
      }
      effectiveRole = gate.role;
    } catch (error) {
      return noStore({ ok: false, error: "unknown_account", detail: error instanceof Error ? error.message : String(error) }, 404);
    }

    try {
      const players = await rconWith({ host, port, password }, "list");
      const sid = sessionIdFrom(request) ?? newSessionId();
      const stored = putSession(sid, { host, port, password, bot, role: effectiveRole });
      if (!stored) {
        return noStore(
          {
            ok: false,
            error: "too_many_sessions",
            detail: `Gerade sind ${sessionCount()} von ${MAX_SESSIONS} Sitzungen belegt. Bitte später noch einmal verbinden.`,
          },
          503,
        );
      }
      const applied = await applyRole({ host, port, password }, effectiveRole);
      if (applied) {
        return noStore({ ok: false, error: "role_rejected", detail: applied }, 409);
      }
      auditOk(request, "session.create", `${host}:${port} ${bot}${effectiveRole ? ` ${effectiveRole}` : ""}`);
      return noStore({ ok: true, session: publicSession(stored), state: { players } }, 200, {
        "set-cookie": sessionCookie(sid, request),
      });
    } catch (error) {
      const busy = error instanceof RconBusy;
      console.warn(`[session] connect ${host}:${port} failed: ${error instanceof Error ? error.message : String(error)}`);
      return noStore(
        {
          ok: false,
          error: busy ? "rcon_busy" : "rcon_failed",
          detail: busy
            ? "Der Server beantwortet gerade eine andere Anfrage. Bitte in einem Moment noch einmal auf „Verbinden“."
            : "Der Server hat nicht geantwortet. Prüfen: RCON aktiv, Port richtig, Passwort wie in server.properties.",
        },
        busy ? 503 : 502,
      );
    }
  }

  const sid = sessionIdFrom(request);
  const session = getSession(sid);
  if (!sid || !session) return noStore({ ok: false, error: "no session - connect first" }, 409);
  const target = { host: session.host, port: session.port, password: session.password };

  if (action === "spawn") {
    const output = await rconWith(target, "aibrain spawn");
    return noStore({ ok: true, output, state: await snapshot(session.host, session.port, session.password, session.bot) });
  }

  if (action === "role") {
    const requestedRole = (body?.role ?? "").trim();
    // `allrounder` heißt: Standard, also Rolle zurücksetzen (siehe /api/roles).
    const role = requestedRole === ALLROUNDER ? "" : requestedRole;
    if (!role) {
      setSessionRole(sid, null);
      const output = await rconWith(target, "aibrain role allrounder");
      return noStore({ ok: true, output, session: publicSession(getSession(sid)), state: await snapshot(session.host, session.port, session.password, session.bot) });
    }
    if (!(await roleById(role))) {
      return noStore({ ok: false, error: "unknown_role", detail: `role '${role}' unbekannt` }, 400);
    }
    // BIZ-1: a specialist tier owns exactly one role. Reject the switch here so
    // the drawer shows the plan limit instead of failing at the next task.
    let owned: ReturnType<typeof getAccount>;
    try {
      owned = getAccount(accountId(request));
    } catch (error) {
      return noStore({ ok: false, error: "unknown_account", detail: error instanceof Error ? error.message : String(error) }, 404);
    }
    const gate = roleGate(owned, role, new Date(), await roleNames());
    if (!gate.ok) {
      return noStore({ ok: false, error: gate.code, detail: gate.detail, quota: gate.quota }, 403);
    }
    const problem = await applyRole(target, role);
    if (problem) return noStore({ ok: false, error: "role_rejected", detail: problem }, 409);
    setSessionRole(sid, role);
    auditOk(request, "session.role", role);
    return noStore({
      ok: true,
      output: `ROLE ${role}`,
      session: publicSession(getSession(sid)),
      state: await snapshot(session.host, session.port, session.password, session.bot),
    });
  }

  if (action === "task") {
    const task = (body?.task ?? "").trim();
    if (!task) return noStore({ ok: false, error: "task required" }, 400);
    if (task.length > 500 || /["\r\n]/.test(task)) {
      return noStore({ ok: false, error: "task: max 500 chars, no quotes or newlines" }, 400);
    }
    // Läuft schon etwas, sagt die Konsole was — statt einer nichtssagenden
    // Fehlermeldung (12:02:47 „Der Agent ist belegt …"). 409, damit die UI
    // die laufende Aufgabe und einen Stopp-Knopf zeigen kann.
    const liveRaw = await rconWith(target, "aibrain live").catch(() => "");
    try {
      const live = JSON.parse(liveRaw) as {
        agent?: { state?: string; detail?: string; task?: { text?: string; step?: number; maxSteps?: number } };
      };
      const state = live.agent?.state ?? "idle";
      if (state !== "idle") {
        return noStore(
          {
            ok: false,
            error: "busy",
            detail: `Es läuft noch: „${live.agent?.task?.text ?? "unbekannt"}" (Schritt ${live.agent?.task?.step ?? "?"}/${live.agent?.task?.maxSteps ?? "?"}, ${state}).`,
            live,
          },
          409,
        );
      }
    } catch {
      /* ohne live-Daten geht es normal weiter */
    }
    const response = await runAccounted(request, session, target, sid, {
      source: "task",
      task,
      command: `aibrain task "${task}"`,
    });
    if (response.status === 200) auditOk(request, "session.task", task);
    return response;
  }

  if (action === "stop") {
    // WEB-8 live: the chat's stop button. Cancels the running task only — the
    // session and the spawned bot stay, so the next task can start right away.
    const output = await rconWith(target, "aibrain stop", 15000);
    auditOk(request, "session.stop");
    return noStore({
      ok: true,
      output,
      session: publicSession(getSession(sid)),
      state: await snapshot(session.host, session.port, session.password, session.bot),
    });
  }

  if (action === "skill") {
    const skill = (body?.skill ?? "").trim();
    const args = (body?.args ?? {}) as Record<string, unknown>;
    if (!ALLOWED_SKILLS.has(skill)) {
      return noStore({ ok: false, error: `skill not allowed: ${skill}` }, 400);
    }
    if (session.role) {
      const preset = await roleById(session.role);
      if (preset && !roleAllowsSkill(preset, skill)) {
        return noStore(
          {
            ok: false,
            error: "skill_not_in_role",
            detail: `${preset.displayName} kann das nicht — erlaubt: ${preset.skills.join(", ") || preset.tools.slice(0, 6).join(", ")}`,
          },
          400,
        );
      }
    }
    const payload = JSON.stringify(args);
    if (payload.length > 200) return noStore({ ok: false, error: "args too long" }, 400);
    const response = await runAccounted(request, session, target, sid, {
      source: "skill",
      task: `${skill} ${payload}`,
      command: `aibrain tool ${skill} ${payload}`,
    });
    if (response.status === 200) auditOk(request, "session.skill", `${skill} ${payload}`);
    return response;
  }

  if (action === "guard") {
    // QA-2: operator view on the destructive-action guard. Admin ops, so they
    // do not consume quota — but they still need a live session target.
    const op = (body?.op ?? "status").trim();
    const commands: Record<string, string> = {
      status: "aibrain guard",
      log: "aibrain guard log",
      panic: "aibrain guard panic",
      clear: "aibrain guard clear",
      reload: "aibrain guard reload",
    };
    let command = commands[op];
    if (op === "mode") {
      const mode = (body?.mode ?? "").trim();
      if (!["off", "warn", "block", "dry-run"].includes(mode)) {
        return noStore({ ok: false, error: `guard mode must be off|warn|block|dry-run` }, 400);
      }
      command = `aibrain guard mode ${mode}`;
    }
    if (!command) return noStore({ ok: false, error: `unknown guard op: ${op}` }, 400);
    const output = await rconWith(target, command, 15000);
    auditOk(request, "session.guard", `${op}${op === "mode" ? ` ${body?.mode ?? ""}` : ""}`);
    return noStore({ ok: true, op, output });
  }

  if (action === "remove") {
    const output = await rconWith(target, "aibrain remove");
    auditOk(request, "session.remove", session.host);
    return noStore({ ok: true, output, state: await snapshot(session.host, session.port, session.password, session.bot) });
  }

  return noStore({ ok: false, error: `unknown action: ${action}` }, 400);
}

export async function DELETE(request: Request) {
  const denied = guard(request, "auth", { route: "/api/session", action: "session.logout", audit: true });
  if (denied) return denied;
  const sid = sessionIdFrom(request);
  const session = getSession(sid);
  if (sid && session) {
    await closePending({ host: session.host, port: session.port, password: session.password }, sid);
  }
  const orphan = takePending(sid);
  if (orphan) {
    completeTask(orphan.usage, "unknown", Date.now() - orphan.startedAt, "Session beendet, bevor Telemetrie vorlag", {
      taskId: orphan.taskId,
    });
  }
  if (sid) clearSession(sid);
  auditOk(request, "session.logout");
  const response = noStore({ ok: true, session: null }, 200);
  response.headers.append("set-cookie", clearedCookie(request));
  response.headers.append("set-cookie", clearedSessionCookie(request));
  return response;
}
