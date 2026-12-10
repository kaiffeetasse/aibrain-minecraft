"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { loginWithToken } from "@/lib/client-auth";
import { CircleStop, Play, Plug, Skull, TreePine, Unplug, Zap } from "lucide-react";

import { Card, CardBody, CardHead } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge, StatusDot } from "@/components/ui/badge";
import { Field, Input } from "@/components/ui/input";
import { describeError } from "@/lib/error-text";
import { eventLabel, eventText } from "@/lib/events-de";

type SessionInfo = { host: string; port: number; bot: string; role?: string | null; connectedForSeconds: number };
type GuardInfo = {
  mode: string;
  panic: boolean;
  denials: number;
  recent: { ts: string; tool: string; target: string; rule: string; verdict: string }[];
};
type Role = {
  id: string;
  displayName: string;
  icon: string;
  priceTier: string;
  tools: string[];
  skills: string[];
  capabilities: { can: string[]; cannot: string[] };
};
type LiveEvent = { seq: number; ts: number; type: string; data?: Record<string, unknown> };
type LiveTask = { id?: string; text?: string; source?: string; step?: number; maxSteps?: number };
type Live = {
  agent?: { state?: string; detail?: string; lastResult?: string; task?: LiveTask | null };
  eventSeq?: number;
};
type State = {
  players?: string;
  status?: string;
  bot?: string;
  live?: Live | null;
  events?: LiveEvent[];
} | null;
type Quota = {
  tier: string;
  label: string;
  limit: number | null;
  used: number;
  remaining: number | null;
  credits: number | null;
  maxRuntimeMin: number;
  watermark: boolean;
  exhausted: boolean;
  upgrade: string | null;
  resetsAt: string;
};
type Answer = {
  ok: boolean;
  error?: string;
  detail?: string;
  output?: string;
  session?: SessionInfo | null;
  state?: State;
  quota?: Quota;
};
type LogLine = { at: string; kind: "ok" | "fail" | "info"; text: string };

const STORAGE = "aibrain.session";

const DIMENSION: Record<string, string> = {
  "minecraft:overworld": "Oberwelt",
  "minecraft:the_nether": "Nether",
  "minecraft:the_end": "End",
};

const MODE: Record<string, string> = {
  survival: "Überleben",
  creative: "Kreativ",
  adventure: "Abenteuer",
  spectator: "Zuschauer",
};

type Parsed = {
  name?: string;
  pos?: string;
  hp?: string;
  food?: string;
  dim?: string;
  mode?: string;
  task?: string;
  last?: string;
};

/** The mod answers `aibrain status` as `Bot 'Name' | Pos x y z | HP n | …`. */
function parseStatus(status: string | undefined): Parsed {
  if (!status) return {};
  const parsed: Parsed = {};
  for (const raw of status.split("|")) {
    const field = raw.trim();
    if (!field) continue;
    const space = field.indexOf(" ");
    const key = space === -1 ? field : field.slice(0, space);
    const value = space === -1 ? "" : field.slice(space + 1).trim();
    if (!value) continue;
    if (key === "Pos") parsed.pos = value;
    else if (key === "HP") parsed.hp = value;
    else if (key === "Food") parsed.food = value;
    else if (key === "Dim") parsed.dim = value;
    else if (key === "Mode") parsed.mode = value;
    else if (key === "Task") parsed.task = value;
    else if (key === "Last") parsed.last = value;
    else if (field.includes("'")) parsed.name = field.split("'")[0].trim();
  }
  return parsed;
}

/** `FAIL 18:00:56 {"ok":false,"skill":"gather_wood","error":"…"}` → readable one-liner. */
function summarizeLast(last: string | undefined): string | null {
  if (!last || last === "no task yet") return null;
  const head = last.match(/^(OK|FAIL)\s+(\d{2}:\d{2}:\d{2})\s*(.*)$/);
  if (!head) return last;
  const [, state, time, rest] = head;
  let detail = rest;
  try {
    const data = JSON.parse(rest) as { skill?: string; error?: string; gained?: number; stopped?: string };
    const bits = [data.skill, data.error ?? data.stopped, typeof data.gained === "number" ? `+${data.gained}` : null];
    detail = bits.filter(Boolean).join(" · ");
  } catch {
    /* plain text stays as is */
  }
  return `${state === "OK" ? "erfolgreich" : "fehlgeschlagen"} ${time}${detail ? ` · ${detail}` : ""}`;
}

/** `There are 1 of a max of 10 players online: AIBrain` → `1/10 · AIBrain`. */
function parsePlayers(players: string | undefined): string {
  if (!players) return "—";
  const match = players.match(/There are (\d+) of a max of (\d+) players online:?\s*(.*)/i);
  if (!match) return players;
  const [, online, max, names] = match;
  return names.trim() ? `${online}/${max} · ${names.trim()}` : `${online}/${max}`;
}

function now(): string {
  return new Date().toLocaleTimeString("de-DE", { hour12: false });
}

export default function ConnectPage() {
  const [host, setHost] = useState("127.0.0.1");
  const [port, setPort] = useState("25574");
  const [password, setPassword] = useState("");
  const [bot, setBot] = useState("AIBrain");
  const [token, setToken] = useState("");
  const [task, setTask] = useState("chop 10 logs");
  const [session, setSession] = useState<SessionInfo | null>(null);
  const [roles, setRoles] = useState<Role[]>([]);
  const [role, setRoleId] = useState("allrounder");
  const [state, setState] = useState<State>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [quota, setQuota] = useState<Quota | null>(null);
  const [guard, setGuard] = useState<GuardInfo | null>(null);
  const [preset, setPreset] = useState(false);
  // Demo-Zugang nur nach ausdrücklichem Klick (Tester: leerer Klick verband still
  // mit unserem Server und wirkte wie der eigene).
  const [usePreset, setUsePreset] = useState(false);
  const [log, setLog] = useState<LogLine[]>([]);
  const timer = useRef<ReturnType<typeof setInterval> | null>(null);
  const pollError = useRef<string | null>(null);

  const push = useCallback((kind: LogLine["kind"], text: string) => {
    setLog((entries) => [{ at: now(), kind, text }, ...entries].slice(0, 60));
  }, []);

  useEffect(() => {
    // One tick later: the prefill must not become part of the first render's
    // state cascade (react-hooks/set-state-in-effect).
    let prefilled = false;
    const prefill = setTimeout(() => {
      const saved = localStorage.getItem(STORAGE);
      if (!saved) return;
      try {
        const parsed = JSON.parse(saved) as { host?: string; port?: string; bot?: string };
        if (parsed.host) setHost(parsed.host);
        if (parsed.port) setPort(parsed.port);
        if (parsed.bot) setBot(parsed.bot);
        prefilled = true;
      } catch {
        /* fall through to the server defaults */
      }
    }, 0);
    // Immer die Deployment-Defaults holen: sie sagen, ob unser Server mit
    // hinterlegtem Zugang existiert (`preset`) — dann braucht es kein Passwort.
    void fetch("/api/defaults", { cache: "no-store" })
      .then((response) => response.json())
      .then((data: { host?: string | null; port?: number | null; preset?: boolean }) => {
        setPreset(Boolean(data.preset));
        if (prefilled) return;
        if (data.host) setHost(data.host);
        if (data.port) setPort(String(data.port));
      })
      .catch(() => undefined);
    return () => clearTimeout(prefill);
  }, []);

  // The login cookie authenticates the first poll. The header stays for the
  // tab where the code was just typed, before the cookie round-trip lands.
  const authHeaders = useCallback((): Record<string, string> => {
    return token ? { "x-aibrain-token": token } : {};
  }, [token]);

  const call = useCallback(
    async (body: Record<string, unknown>, method = "POST"): Promise<Answer> => {
      // GET/DELETE must not carry a body: fetch throws and the poll dies silently.
      const sendsBody = method === "POST" || method === "PUT" || method === "PATCH";
      const response = await fetch("/api/session", {
        method,
        headers: {
          "content-type": "application/json",
          ...authHeaders(),
        },
        body: sendsBody ? JSON.stringify(body) : undefined,
      });
      return (await response.json().catch(() => ({ ok: false, error: `HTTP ${response.status}` }))) as Answer;
    },
    [authHeaders],
  );

  const loadQuota = useCallback(async () => {
    try {
      const response = await fetch("/api/quota", { headers: authHeaders() });
      const answer = (await response.json()) as { ok: boolean; quota?: Quota; error?: string };
      if (answer.ok && answer.quota) setQuota(answer.quota);
    } catch {
      /* the plan badge is informative; a failed fetch must not break the console */
    }
  }, [authHeaders]);

  const loadRoles = useCallback(async () => {
    try {
      const response = await fetch("/api/roles", { headers: authHeaders() });
      const answer = (await response.json()) as { ok: boolean; roles?: Role[] };
      if (answer.ok && answer.roles) setRoles(answer.roles);
    } catch {
      /* the console stays usable without the presets */
    }
  }, [authHeaders]);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void loadQuota();
    void loadRoles();
  }, [loadQuota, loadRoles]);

  const loadGuard = useCallback(async () => {
    if (!session) {
      setGuard(null);
      return;
    }
    const status = await call({ action: "guard", op: "status" });
    const log = await call({ action: "guard", op: "log" });
    const text = typeof status.output === "string" ? status.output : "";
    const mode = text.match(/mode=([a-z-]+)/)?.[1] ?? "?";
    const panic = /panic=true/.test(text);
    const denials = Number(text.match(/denials=(\d+)/)?.[1] ?? 0);
    let recent: GuardInfo["recent"] = [];
    try {
      const entries = JSON.parse(typeof log.output === "string" ? log.output : "[]") as GuardInfo["recent"];
      if (Array.isArray(entries)) recent = entries.slice(-3).reverse();
    } catch {
      /* a broken audit file must not break the card */
    }
    setGuard({ mode, panic, denials, recent });
  }, [call, session]);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void loadGuard();
  }, [loadGuard]);

  const refresh = useCallback(async () => {
    try {
      const answer = await call({}, "GET");
      if (answer.session) setSession(answer.session);
      if (answer.state) {
        setState((current) => ({ ...current, ...answer.state }));
      }
      pollError.current = null;
    } catch (error) {
      const text = error instanceof Error ? error.message : String(error);
      if (pollError.current !== text) {
        pollError.current = text;
        push("fail", `Statusabfrage fehlgeschlagen: ${text}`);
      }
    }
  }, [call, push]);

  useEffect(() => {
    // The session lives in the server process: after a reload the console must
    // re-attach instead of pretending nobody is connected.
    // eslint-disable-next-line react-hooks/set-state-in-effect -- refresh() adopts the live session
    void refresh();
  }, [refresh]);

  useEffect(() => {
    if (timer.current) clearInterval(timer.current);
    if (!session) return;
    timer.current = setInterval(() => void refresh(), 2000);
    return () => {
      if (timer.current) clearInterval(timer.current);
    };
  }, [session, refresh]);

  async function connect() {
    setBusy("connect");
    if (token.trim()) await loginWithToken(token);
    localStorage.setItem(STORAGE, JSON.stringify({ host, port, bot }));
    // Rolle nur mitschicken, wenn die Liste sie kennt: der Anzeige-Default
    // ("allrounder") ist kein Preset und wurde sonst mit 400 abgelehnt.
    const chosenRole = roles.some((entry) => entry.id === role) ? role : undefined;
    if (!password && !(preset && usePreset)) {
      push("fail", "Bitte das Server-Passwort (RCON) eintragen — oder unten „Demo-Server verbinden“ wählen.");
      setBusy(null);
      return;
    }
    const answer = password
      ? await call({ action: "connect", host, port: Number(port), password, bot, role: chosenRole })
      : await call({ action: "connect", preset: true, bot, role: chosenRole });
    setBusy(null);
    if (answer.ok && answer.session) {
      setSession(answer.session);
      setState(answer.state ?? null);
      setPassword("");
      push("ok", `Verbunden mit ${answer.session.host}:${answer.session.port} als ${answer.session.bot}`);
      void refresh();
    } else {
      push("fail", describeError(answer.error, answer.detail));
    }
  }

  const liveAgent = state?.live?.agent ?? null;
  const liveState = liveAgent?.state ?? "idle";
  const liveTask = liveAgent?.task ?? null;
  const liveEvents = useMemo(() => (state?.events ?? []).slice().reverse(), [state?.events]);

  async function stop() {
    setBusy("stop");
    const answer = await call({ action: "stop" });
    setBusy(null);
    if (answer.state) setState((current) => ({ ...current, ...answer.state }));
    if (answer.ok) push("ok", "Aufgabe gestoppt.");
    else push("fail", describeError(answer.error, answer.detail));
    void refresh();
  }

  async function run(action: "spawn" | "task" | "remove" | "skill", skill?: string, args?: Record<string, unknown>) {
    if (action === "remove" && !window.confirm("Virtuellen Spieler wirklich vom Server entfernen?")) return;
    setBusy(action + (skill ?? ""));
    const payload =
      action === "task"
        ? { action, task }
        : action === "skill"
          ? { action, skill, args }
          : { action };
    const answer = await call(payload);
    setBusy(null);
    if (answer.state) setState((current) => ({ ...current, ...answer.state }));
    if (answer.quota) setQuota(answer.quota);
    if (answer.ok) push("ok", answer.output || `${action} ausgeführt`);
    else push("fail", describeError(answer.error, answer.detail));
    if (!answer.quota && action !== "spawn" && action !== "remove") void loadQuota();
  }

  async function switchRole(id: string) {
    setBusy("role");
    const answer = await call({ action: "role", role: id === "allrounder" ? "" : id });
    setBusy(null);
    if (answer.state) setState((current) => ({ ...current, ...answer.state }));
    if (answer.ok) {
      setRoleId(id);
      if (answer.session) setSession(answer.session);
      push("ok", `Rolle: ${id === "allrounder" ? "Alleskönner" : id}`);
    } else {
      push("fail", describeError(answer.error, answer.detail));
    }
  }

  async function guardOp(op: string, mode?: string) {
    if (op === "panic" && !window.confirm("Alles anhalten? Der Bot bricht die laufende Aufgabe sofort ab und führt nichts mehr aus.")) return;
    setBusy("guard");
    const answer = await call({ action: "guard", op, mode });
    setBusy(null);
    if (answer.ok) {
      push("ok", typeof answer.output === "string" ? answer.output : `guard ${op}`);
      void loadGuard();
    } else {
      push("fail", describeError(answer.error, answer.detail));
    }
  }

  async function disconnect() {
    await call({}, "DELETE");
    setSession(null);
    setState(null);
    push("info", "Session beendet.");
  }

  const parsed = useMemo(() => parseStatus(state?.status), [state?.status]);
  const players = useMemo(() => parsePlayers(state?.players), [state?.players]);
  const taskLabel = !parsed.task || parsed.task === "idle" ? "keine Aufgabe" : parsed.task;
  const isWorking = taskLabel !== "keine Aufgabe" && taskLabel !== "no task yet";
  const uptime = session ? Math.floor(session.connectedForSeconds / 60) : 0;
  const botOnline = Boolean(session && state?.players?.includes(session.bot));
  const activeRole = roles.find((entry) => entry.id === role) ?? null;
  const skillBlocked = (skill: string) =>
    Boolean(activeRole && activeRole.tools.length > 0 && !activeRole.tools.includes(skill) && !activeRole.skills.includes(skill));

  // Ohne Limit (Dev) gibt es nichts anzuzeigen — kein "16/20 Aufgaben"-Badge.
  const quotaChip = quota && (quota.limit !== null || quota.credits !== null) ? (
    <Badge tone={quota.exhausted ? "danger" : quota.watermark ? "neutral" : "accent"}>
      {quota.label}
      {quota.remaining === null
        ? quota.credits !== null
          ? ` · ${quota.credits} Guthaben`
          : " · unbegrenzt"
        : ` · ${quota.used}/${quota.limit} Aufgaben`}
    </Badge>
  ) : null;

  const connectionChip = !session ? (
    <Badge tone="neutral" dot>
      nicht verbunden
    </Badge>
  ) : (
    <Badge tone="accent" dot>
      RCON verbunden{uptime >= 1 ? ` · ${uptime} min` : ""}
    </Badge>
  );

  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="eyebrow">Live-Konsole</p>
          <h2 className="mt-1 text-[19px] font-semibold tracking-[-0.01em]">
            {session ? "Bot steuern" : "Agent in den Server einladen"}
          </h2>
          <p className="mt-1 max-w-2xl text-[12.5px] text-muted">
            {session
              ? "Verbunden. Aufgabe geben oder einen Schnellstart nutzen — der Agent läuft als echter Spieler auf dem Server."
              : "RCON-Zugang eintragen, Bot spawnen, Aufgabe geben — der Agent läuft als echter Spieler auf dem Server. Du schaust in deinem eigenen Minecraft-Client zu."}
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {quotaChip}
          {connectionChip}
        </div>
      </div>
      {quota?.watermark ? (
        <p className="text-[11px] text-muted">
          Free-Tarif: {quota.maxRuntimeMin} min pro Aufgabe, keine Erinnerung über Sessions.
          {quota.upgrade ? ` ${quota.upgrade}` : " Kontingent wird monatlich zurückgesetzt."}
        </p>
      ) : null}

      <div className="grid grid-cols-[minmax(0,1fr)] gap-4 xl:grid-cols-[356px_minmax(0,1fr)]">
        {/* Verbindung ------------------------------------------------------ */}
        <div className="flex flex-col gap-4">
          <Card>
            <CardHead
              title="Server"
              hint={session ? "verbunden — Felder gesperrt" : "RCON-Zugang, nur im Speicher gehalten"}
              action={
                session ? (
                  <Button variant="secondary" size="sm" onClick={disconnect} disabled={busy !== null}>
                    <Unplug size={13} strokeWidth={1.8} /> Trennen
                  </Button>
                ) : null
              }
            />
            <CardBody className="flex flex-col gap-3.5">
              <div className="grid grid-cols-[1fr_92px] gap-2.5">
                <Field label="Host / IP">
                  <Input
                    value={host}
                    onChange={(event) => setHost(event.target.value)}
                    placeholder="127.0.0.1"
                    disabled={session !== null}
                  />
                </Field>
                <Field label="RCON-Port">
                  <Input
                    value={port}
                    onChange={(event) => setPort(event.target.value)}
                    placeholder="25574"
                    disabled={session !== null}
                  />
                </Field>
              </div>
              <Field
                label="RCON-Passwort"
                hint={preset ? "Leer lassen — unser Server hat den Zugang hinterlegt." : undefined}
              >
                <Input
                  type="password"
                  value={password}
                  onChange={(event) => setPassword(event.target.value)}
                  placeholder={preset ? "hinterlegt (mc.kai.gg)" : "••••••••"}
                  disabled={session !== null}
                />
              </Field>
              <Field label="Bot-Name" hint="Erscheint so in der Spielerliste.">
                <Input value={bot} onChange={(event) => setBot(event.target.value)} placeholder="AIBrain" />
              </Field>
              <Field label="Control-Token" hint="Bei play.kai.gg setzt der Proxy ihn automatisch.">
                <Input
                  type="password"
                  value={token}
                  onChange={(event) => setToken(event.target.value)}
                  placeholder="nur im LAN nötig"
                />
              </Field>

              {!session && preset ? (
                <div className="rounded-[8px] border border-line bg-surface-2 p-3">
                  <p className="text-[11.5px] leading-snug text-muted">
                    Kein eigener Server zur Hand? Der Demo-Server läuft bei uns ({host}:{port}) — dort ist
                    Blockmate schon eingerichtet.
                  </p>
                  <Button
                    variant="secondary"
                    onClick={() => {
                      setUsePreset(true);
                      setPassword("");
                      setHost(host);
                      setPort(port);
                      void connect();
                    }}
                    disabled={busy !== null}
                    className="mt-2 w-full"
                  >
                    Demo-Server verbinden
                  </Button>
                </div>
              ) : null}

              {session ? (
                <Button variant="secondary" onClick={connect} disabled={busy !== null} className="w-full">
                  <Plug size={14} strokeWidth={1.8} /> Neu verbinden
                </Button>
              ) : (
                <Button variant="primary" onClick={connect} disabled={busy !== null} className="w-full">
                  <Plug size={14} strokeWidth={1.8} /> Verbinden
                </Button>
              )}
            </CardBody>
          </Card>

          <Card>
            <CardHead
              title="Rolle"
              hint="Weniger Tools = kürzerer Prompt, weniger Fehlgriffe"
              action={
                activeRole ? (
                  <Badge tone={activeRole.id === "allrounder" ? "neutral" : "accent"}>{activeRole.priceTier}</Badge>
                ) : null
              }
            />
            <CardBody className="flex flex-col gap-3">
              <div className="flex flex-wrap gap-1.5">
                {roles.map((entry) => (
                  <button
                    key={entry.id}
                    type="button"
                    onClick={() => void switchRole(entry.id)}
                    disabled={!session || busy !== null}
                    className={
                      "rounded-[3px] border px-2 py-1 text-[11.5px] transition-colors disabled:opacity-40 " +
                      (entry.id === role
                        ? "border-accent/60 bg-accent/10 text-accent"
                        : "border-line text-muted hover:text-foreground")
                    }
                  >
                    <span aria-hidden>{entry.icon} </span>
                    {entry.displayName}
                  </button>
                ))}
                {roles.length === 0 ? <p className="text-[11.5px] text-muted">Presets nicht ladbar (/api/roles).</p> : null}
              </div>
              {activeRole ? (
                <div className="flex flex-col gap-1.5">
                  <p className="text-[11.5px] text-muted">
                    <span className="text-foreground">Kann:</span> {activeRole.capabilities.can.join(" · ")}
                  </p>
                  {activeRole.capabilities.cannot.length > 0 ? (
                    <p className="text-[11.5px] text-muted">
                      <span className="text-foreground">Kann nicht:</span> {activeRole.capabilities.cannot.join(" · ")}
                    </p>
                  ) : null}
                  {activeRole.tools.length > 0 ? (
                    <p className="font-mono text-[10.5px] leading-relaxed text-muted">
                      {activeRole.tools.length} Tools registriert: {activeRole.tools.join(", ")}
                    </p>
                  ) : null}
                </div>
              ) : null}
              {!session ? <p className="text-[11px] text-muted">Rolle gilt ab Verbindung.</p> : null}
            </CardBody>
          </Card>

          <Card>
            <CardHead
              title="Guard"
              hint="Was der Bot nicht anfassen darf — hart auf dem Server"
              action={
                guard ? (
                  <Badge tone={guard.panic ? "danger" : guard.mode === "off" ? "warn" : "ok"}>
                    {guard.panic ? "ALLES ANGEHALTEN" : guard.mode}
                  </Badge>
                ) : null
              }
            />
            <CardBody className="flex flex-col gap-3">
              <div className="flex flex-wrap gap-1.5">
                {["off", "warn", "block", "dry-run"].map((mode) => (
                  <button
                    key={mode}
                    type="button"
                    onClick={() => void guardOp("mode", mode)}
                    disabled={!session || busy !== null}
                    className={
                      "rounded-[3px] border px-2 py-1 font-mono text-[11px] transition-colors disabled:opacity-40 " +
                      (guard?.mode === mode
                        ? "border-accent/60 bg-accent/10 text-accent"
                        : "border-line text-muted hover:text-foreground")
                    }
                  >
                    {mode}
                  </button>
                ))}
                <button
                  type="button"
                  onClick={() => void guardOp(guard?.panic ? "clear" : "panic")}
                  disabled={!session || busy !== null}
                  className="rounded-[3px] border border-chip-danger-line bg-chip-danger-bg px-2 py-1 text-[11px] text-danger transition-opacity disabled:opacity-40"
                >
                  {guard?.panic ? "Panic lösen" : "Panic"}
                </button>
              </div>
              {guard?.recent.length ? (
                <ul className="flex flex-col gap-1">
                  {guard.recent.map((entry) => (
                    <li key={entry.ts + entry.tool + entry.target} className="font-mono text-[10.5px] text-muted">
                      <span className={entry.verdict === "deny" ? "text-danger" : "text-chip-warn-fg"}>
                        {entry.verdict}
                      </span>{" "}
                      {entry.ts.slice(11)} {entry.tool} → {entry.target} <span className="text-foreground/60">({entry.rule})</span>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="text-[11.5px] text-muted">
                  {session ? "Keine Verweigerungen seit dem Start." : "Modus und letzte Verweigerungen erscheinen nach dem Verbinden."}
                </p>
              )}
            </CardBody>
          </Card>

          <Card>
            <CardHead title="Schnellstart" hint="Läuft ohne LLM, deterministisch" />
            <CardBody className="flex flex-col gap-2">
              <Button
                variant="secondary"
                onClick={() => run("skill", "gather_wood", { count: 10 })}
                disabled={!session || busy !== null || skillBlocked("gather_wood")}
                className="justify-start"
              >
                <TreePine size={14} strokeWidth={1.8} /> Holzfäller: 10 Holz
              </Button>
              <Button
                variant="secondary"
                onClick={() => run("spawn")}
                disabled={!session || botOnline || busy !== null}
                className="justify-start"
              >
                <Zap size={14} strokeWidth={1.8} /> {botOnline ? "Bot ist online" : "Bot spawnen"}
              </Button>
              <Button
                variant="danger"
                onClick={() => run("remove")}
                disabled={!session || busy !== null}
                className="justify-start"
              >
                <Skull size={14} strokeWidth={1.8} /> Bot entfernen
              </Button>
              {!session ? (
                <p className="pt-1 text-[11.5px] text-muted">Erst verbinden — dann sind die Aktionen aktiv.</p>
              ) : null}
            </CardBody>
          </Card>
        </div>

        {/* Live ------------------------------------------------------------ */}
        <div className="flex min-w-0 flex-col gap-4">
          <Card>
            <CardHead
              title="Live-Aktivität"
              hint={
                !session
                  ? "Noch nicht verbunden"
                  : liveTask?.text
                    ? `${liveTask.text}`
                    : "bereit für die nächste Aufgabe"
              }
              action={
                liveState !== "idle" ? (
                  <Button variant="secondary" size="sm" onClick={stop} disabled={busy !== null}>
                    <CircleStop size={13} strokeWidth={1.8} /> Stoppen
                  </Button>
                ) : (
                  <span className="row text-[11.5px] text-muted">
                    <StatusDot state={!session ? "idle" : "ok"} />
                    {!session ? "offline" : "bereit"}
                  </span>
                )
              }
            />
            <CardBody className="flex flex-col gap-3">
              {!session ? (
                <p className="py-4 text-center text-[12.5px] text-muted">
                  Verbinde dich, dann siehst du hier jeden Schritt des Agenten.
                </p>
              ) : (
                <>
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge tone={liveState === "idle" ? "neutral" : "accent"}>
                      {liveState === "thinking" ? "denkt" : liveState === "acting" ? "handelt" : "wartet"}
                    </Badge>
                    {liveAgent?.detail ? (
                      <span className="mono text-[11.5px] text-muted">{liveAgent.detail}</span>
                    ) : null}
                    {liveTask?.step ? (
                      <span className="text-[11.5px] text-muted">
                        Schritt {liveTask.step}/{liveTask.maxSteps ?? "?"}
                      </span>
                    ) : null}
                  </div>
                  {liveTask?.text ? (
                    <div className="rounded-[8px] border border-line bg-surface-2 p-3">
                      <p className="eyebrow">Aufgabe</p>
                      <p className="mt-1 text-[12.5px] text-fg [overflow-wrap:anywhere]">{liveTask.text}</p>
                    </div>
                  ) : null}
                  <div className="flex min-w-0 flex-col gap-1.5">
                    <p className="eyebrow">Was gerade passiert</p>
                    {liveEvents.length === 0 ? (
                      <p className="text-[12px] text-muted">Noch keine Ereignisse.</p>
                    ) : (
                      <ul className="flex max-h-64 min-w-0 flex-col gap-1 overflow-y-auto pr-1">
                        {liveEvents.slice(0, 12).map((event) => {
                          const data = event.data ?? {};
                          const tone =
                            event.type === "tool_result"
                              ? data.ok === false
                                ? "text-danger"
                                : "text-ok"
                              : event.type === "task_finished"
                                ? "text-accent"
                                : "text-fg";
                          return (
                            <li key={event.seq} className="flex min-w-0 gap-2 text-[11.5px]">
                              <span className="mono shrink-0 text-muted">
                                {new Date(event.ts).toLocaleTimeString("de-DE", { hour12: false })}
                              </span>
                              <span className={`shrink-0 ${tone}`}>{eventLabel(event.type)}</span>
                              <span className="min-w-0 truncate text-muted" title={eventText(event)}>
                                {eventText(event)}
                              </span>
                            </li>
                          );
                        })}
                      </ul>
                    )}
                  </div>
                </>
              )}
            </CardBody>
          </Card>

          <Card>
            <CardHead
              title="Live-Status"
              hint={session ? `${parsed.name ?? session.bot} auf ${session.host}:${session.port}` : "Noch nicht verbunden"}
              action={
                <span className="row text-[11.5px] text-muted">
                  <StatusDot state={!session ? "idle" : isWorking ? "live" : "ok"} />
                  {!session ? "offline" : isWorking ? "arbeitet" : "bereit"}
                </span>
              }
            />
            <CardBody className="grid gap-4 md:grid-cols-2 [&>*]:min-w-0">
              {!session || !state?.status ? (
                <div className="md:col-span-2">
                  <p className="py-6 text-center text-[12.5px] text-muted">
                    {!session
                      ? "Noch keine Verbindung. Trag Host, Port und RCON-Passwort links ein."
                      : "Verbunden — warte auf die erste Statusmeldung des Bots …"}
                  </p>
                </div>
              ) : (
                <>
                  <dl className="min-w-0">
                    <div className="kv">
                      <dt>Spieler</dt>
                      <dd>{players}</dd>
                    </div>
                    <div className="kv">
                      <dt>Position</dt>
                      <dd>{parsed.pos ?? "—"}</dd>
                    </div>
                    <div className="kv">
                      <dt>Leben</dt>
                      <dd>{parsed.hp ?? "—"}</dd>
                    </div>
                    <div className="kv">
                      <dt>Hunger</dt>
                      <dd>{parsed.food ?? "—"}</dd>
                    </div>
                    <div className="kv">
                      <dt>Dimension</dt>
                      <dd>{DIMENSION[parsed.dim ?? ""] ?? parsed.dim?.replace("minecraft:", "") ?? "—"}</dd>
                    </div>
                    <div className="kv">
                      <dt>Modus</dt>
                      <dd>{MODE[parsed.mode ?? ""] ?? parsed.mode ?? "—"}</dd>
                    </div>
                  </dl>

                  <div className="flex min-w-0 flex-col gap-2.5 [min-width:0]">
                    <div className="rounded-[8px] border border-line bg-surface-2 p-3">
                      <p className="eyebrow">Aktuelle Aufgabe</p>
                      <p className="mono mt-1 text-[12.5px] text-fg">{taskLabel}</p>
                      {summarizeLast(parsed.last) ? (
                        <p className="mt-1.5 line-clamp-2 text-[11.5px] text-muted [overflow-wrap:anywhere]">
                          Mod-Protokoll: {summarizeLast(parsed.last)}
                        </p>
                      ) : null}
                    </div>
                    <div className="flex gap-2">
                      <Input
                        value={task}
                        onChange={(event) => setTask(event.target.value)}
                        placeholder="z. B. chop 10 logs"
                        onKeyDown={(event) => {
                          if (event.key === "Enter" && session && task.trim() && busy === null) void run("task");
                        }}
                      />
                      <Button
                        variant="primary"
                        onClick={() => run("task")}
                        disabled={!session || !task.trim() || busy !== null}
                      >
                        <Play size={13} strokeWidth={2} /> Start
                      </Button>
                    </div>
                    <p className="text-[11.5px] text-muted">
                      Live zuschauen: mit deinem Account auf denselben Server joinen. Status aktualisiert
                      sich alle 2 Sekunden.
                    </p>
                  </div>
                </>
              )}
            </CardBody>
          </Card>

          <Card className="min-h-0">
            <CardHead
              title="Protokoll"
              hint="Aktionen dieser Sitzung"
              action={
                log.length ? (
                  <Button variant="ghost" size="sm" onClick={() => setLog([])}>
                    leeren
                  </Button>
                ) : null
              }
            />
            <CardBody>
              {log.length ? (
                <div className="log">
                  {log.map((line, index) => (
                    <div key={`${line.at}-${index}`}>
                      <span className="text-muted">{line.at}</span>{" "}
                      <span className={line.kind === "fail" ? "text-danger" : line.kind === "ok" ? "text-ok" : "text-muted"}>
                        {line.kind === "fail" ? "FEHLER" : line.kind === "ok" ? "OK" : "INFO"}
                      </span>{" "}
                      {line.text}
                    </div>
                  ))}
                </div>
              ) : (
                <p className="py-6 text-center text-[12px] text-muted">
                  Noch keine Aktionen. Verbinde dich mit dem Server, um zu starten.
                </p>
              )}
            </CardBody>
          </Card>
        </div>
      </div>
    </div>
  );
}
