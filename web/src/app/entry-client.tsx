"use client";

import Link from "next/link";
import { loginWithToken } from "@/lib/client-auth";
import { useCallback, useEffect, useRef, useState } from "react";
import { ArrowUp, Boxes, ChevronDown, ExternalLink, Loader2, PanelRightOpen, Plug, X } from "lucide-react";

import { LegalFooter } from "@/components/legal-footer";
import { ThemeToggle } from "@/components/theme-toggle";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { describeError } from "@/lib/error-text";
import { DEFAULT_BOT, cleanTask, liveActivity, liveView, needsUpgrade, parseEntryAddress, parseStatusLine } from "@/lib/entry";

/**
 * WEB-8: the one-field entry. Visible at start: server address, one chat box,
 * one button. Everything else (RCON password, port, token, role) appears only
 * when the server needs it, as a single inline line — never a modal.
 */

type SessionInfo = { host: string; port: number; bot: string; role: string | null; connectedForSeconds: number };
type BotState = { players?: string; status?: string; agent?: string; role?: string; bot?: string } | null;
type Quota = {
  label: string;
  used: number;
  limit: number | null;
  remaining: number | null;
  exhausted: boolean;
  boundRole?: string | null;
};
type Role = { id: string; displayName: string; icon: string };
type Answer = {
  ok: boolean;
  error?: string;
  detail?: string;
  output?: string;
  session?: SessionInfo | null;
  state?: BotState;
  quota?: Quota;
};
type Ping =
  | { state: "idle" }
  | { state: "checking" }
  | { state: "online"; version: string | null; players: string | null }
  | { state: "offline"; text: string };

type Msg = { id: number; role: "agent" | "user"; text: string; at: string };

let msgId = 0;

function stamp(): string {
  return new Date().toLocaleTimeString("de-DE", { hour: "2-digit", minute: "2-digit" });
}

/** `01:23` – elapsed time of the running task, refreshed with every poll. */
function elapsed(since: number): string {
  const total = Math.max(0, Math.floor((Date.now() - since) / 1000));
  return `${String(Math.floor(total / 60)).padStart(2, "0")}:${String(total % 60).padStart(2, "0")}`;
}

/** Raw API codes from the prototype routes get a human sentence here. */
function plainError(code: string | undefined, detail: string | undefined): string {
  if (!code) return detail ?? "Etwas ist schiefgelaufen. Bitte noch einmal versuchen.";
  if (code.startsWith("connect failed")) return "Kein RCON-Zugang. Passwort und Port prüfen — RCON muss in der server.properties aktiviert sein.";
  if (code === "invalid_server" || code === "invalid_target") return "Die Adresse sieht nicht richtig aus. Beispiel: mc.example.com oder mc.example.com:25566.";
  if (code === "unreachable" || code === "dns_failed") return "Der Server ist nicht erreichbar. Stimmt die Adresse?";
  if (code === "server_not_whitelisted") return "Dieser Server ist im Free-Tarif noch nicht freigeschaltet.";
  if (code === "unauthorized" || code === "web_token_not_configured") return "Zugangscode fehlt oder ist falsch.";
  return describeError(code, detail);
}

function shortResult(last: string): string {
  const head = last.match(/^(OK|FAIL)\s+(\d{2}:\d{2}:\d{2})\s*(.*)$/);
  if (!head) return last.slice(0, 240);
  const [, state, time, rest] = head;
  try {
    const data = JSON.parse(rest) as { skill?: string; error?: string; stopped?: string; gained?: number };
    const bits = [data.skill, data.error ?? data.stopped, typeof data.gained === "number" ? `+${data.gained}` : null];
    return `${state === "OK" ? "Erledigt" : "Nicht geschafft"} · ${time}${bits.filter(Boolean).length ? ` · ${bits.filter(Boolean).join(" · ")}` : ""}`;
  } catch {
    return `${state === "OK" ? "Erledigt" : "Nicht geschafft"} · ${time}`;
  }
}

export function EntryClient() {
  const [address, setAddress] = useState("");
  const [freeHosts, setFreeHosts] = useState<string[]>([]);
  // Eigener Server (Mod + RCON) oder fremder Server (Client-Agent).
  const [serverMode, setServerMode] = useState<"own" | "foreign">("own");
  const [task, setTask] = useState("");
  const [password, setPassword] = useState("");
  const [portOverride, setPortOverride] = useState("");
  const [token, setToken] = useState("");
  const [needPassword, setNeedPassword] = useState(false);
  const [needPort, setNeedPort] = useState(false);
  const [needToken, setNeedToken] = useState(false);
  const [showPasswordHelp, setShowPasswordHelp] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [ping, setPing] = useState<Ping>({ state: "idle" });
  const [session, setSession] = useState<SessionInfo | null>(null);
  const [state, setState] = useState<BotState>(null);
  const [messages, setMessages] = useState<Msg[]>([]);
  const [busy, setBusy] = useState<string | null>(null);
  const [drawer, setDrawer] = useState(false);
  const [roles, setRoles] = useState<Role[]>([]);
  const [role, setRole] = useState("");
  const [quota, setQuota] = useState<Quota | null>(null);
  const [online, setOnline] = useState(false);
  // WEB-8 live: what the agent is doing right now, straight from `aibrain status`.
  const [live, setLive] = useState<{ text: string; since: number } | null>(null);
  const [needsPlan, setNeedsPlan] = useState(false);
  const passwordRef = useRef<HTMLInputElement | null>(null);
  const didInit = useRef(false);
  const messagesRef = useRef<HTMLDivElement | null>(null);
  const lastResult = useRef<string | null>(null);

  const push = useCallback((role: Msg["role"], text: string) => {
    setMessages((all) => [...all, { id: (msgId += 1), role, text, at: stamp() }]);
  }, []);

  const headers = useCallback(
    (json = false) => ({
      ...(json ? { "content-type": "application/json" } : {}),
      ...(token ? { "x-aibrain-token": token } : {}),
    }),
    [token],
  );

  const call = useCallback(
    async (body: Record<string, unknown> = {}, method: "GET" | "POST" | "DELETE" = "POST"): Promise<{ status: number; answer: Answer }> => {
      const response = await fetch("/api/session", {
        method,
        headers: headers(method === "POST"),
        body: method === "POST" ? JSON.stringify(body) : undefined,
        cache: "no-store",
      });
      const answer = (await response.json().catch(() => ({ ok: false, error: `HTTP ${response.status}` }))) as Answer;
      return { status: response.status, answer };
    },
    [headers],
  );

  /**
   * Roles and plan counter. WEB-8: both routes answer anonymously (200 with
   * `signedIn: false`), so a first visit costs no 401 in the console; without
   * an account there is simply no quota to show. Called again after a login.
   */
  const loadAccount = useCallback(async () => {
    try {
      const [rolesResponse, quotaResponse] = await Promise.all([
        fetch("/api/roles", { cache: "no-store" }),
        fetch("/api/quota", { cache: "no-store" }),
      ]);
      const rolesData = (await rolesResponse.json().catch(() => ({}))) as { ok?: boolean; roles?: Role[] };
      if (rolesData.ok && rolesData.roles) setRoles(rolesData.roles);
      const quotaData = (await quotaResponse.json().catch(() => ({}))) as { ok?: boolean; quota?: Quota | null };
      if (quotaData.ok) setQuota(quotaData.quota ?? null);
    } catch {
      /* picker and badge are informative only — the entry keeps working */
    }
  }, []);

  // Resume a session that the server still holds (reload, second tab).
  useEffect(() => {
    if (didInit.current) return;
    didInit.current = true;
    void (async () => {
      const response = await fetch("/api/session", { cache: "no-store" });
      const answer = (await response.json().catch(() => ({ ok: false }))) as Answer;
      if (answer.ok && answer.session) {
        setSession(answer.session);
        setState(answer.state ?? null);
        if (answer.session.role) setRole(answer.session.role);
        setAddress(answer.session.host);
        push("agent", `Session von vorher ist noch offen: ${answer.session.bot} auf ${answer.session.host}. Sag mir, was ich tun soll.`);
      }
      void loadAccount();
    })();
  }, [loadAccount, push]);

  useEffect(() => {
    void fetch("/api/defaults", { cache: "no-store" })
      .then((response) => response.json())
      .then((data: { freeHosts?: string[] }) => setFreeHosts(data.freeHosts ?? []))
      .catch(() => undefined);
  }, []);

  // Ping the address while the user types the task — never blocks anything.
  useEffect(() => {
    if (session) return;
    const parsed = parseEntryAddress(address);
    if (!parsed.ok) {
      // eslint-disable-next-line react-hooks/set-state-in-effect
      setPing({ state: "idle" });
      return;
    }
    const timer = setTimeout(() => {
      setPing({ state: "checking" });
      void fetch("/api/ping", {
        method: "POST",
        headers: headers(true),
        body: JSON.stringify({ address }),
      })
        .then(async (response) => ({ status: response.status, body: (await response.json().catch(() => null)) as null | {
          ok: boolean;
          error?: string;
          status?: { online: boolean; version?: string | null; players?: { online: number; max: number } | null };
        } }))
        .then(({ status, body }) => {
          if (status === 401 || status === 503) return setPing({ state: "idle" });
          if (!body?.ok || !body.status) return setPing({ state: "offline", text: plainError(body?.error, undefined) });
          if (!body.status.online) return setPing({ state: "offline", text: "nicht erreichbar" });
          setPing({
            state: "online",
            version: body.status.version ?? null,
            players: body.status.players ? `${body.status.players.online}/${body.status.players.max}` : null,
          });
        })
        .catch(() => setPing({ state: "offline", text: "nicht erreichbar" }));
    }, 700);
    return () => clearTimeout(timer);
  }, [address, headers, session]);

  // WEB-3 3b: the live hub pushes a snapshot every second over SSE — one RCON
  // poll in the web process for all tabs. This effect drives the live line,
  // the online dot and finished tasks; `/api/session` below keeps the session
  // details at a slower cadence (it costs two more RCON commands per call).
  useEffect(() => {
    if (!session || typeof EventSource === "undefined") return;
    const source = new EventSource("/api/live");
    // A snapshot's lastResult may be history from before this chat existed.
    // Only a result that follows real work — a task event or a reported
    // activity — is an answer to what the user just typed.
    let sawActivity = false;
    const onEvent = () => {
      sawActivity = true;
    };
    source.addEventListener("event", onEvent);
    source.addEventListener("task_started", onEvent);
    const onSnapshot = (event: Event) => {
      const frame = event as MessageEvent<string>;
      try {
        const view = liveView(JSON.parse(frame.data));
        setOnline(view.online);
        setLive((previous) => (view.activity ? { text: view.activity, since: previous?.since ?? Date.now() } : null));
        if (view.activity) sawActivity = true;
        if (sawActivity && view.lastResult && view.lastResult !== lastResult.current) {
          lastResult.current = view.lastResult;
          push("agent", shortResult(view.lastResult));
        }
      } catch {
        /* one broken frame must not kill the chat */
      }
    };
    source.addEventListener("snapshot", onSnapshot);
    return () => {
      source.removeEventListener("snapshot", onSnapshot);
      source.removeEventListener("event", onEvent);
      source.removeEventListener("task_started", onEvent);
      source.close();
    };
  }, [push, session]);

  // Polling fallback (no SSE, or an old browser): every 10 s, only when visible.
  useEffect(() => {
    if (!session) return;
    const timer = setInterval(() => {
      if (document.visibilityState !== "visible") return;
      void (async () => {
        const { answer } = await call({}, "GET");
        if (!answer.ok) return;
        setState(answer.state ?? null);
        if (answer.session) setSession(answer.session);
        const bot = answer.session?.bot ?? session.bot;
        setOnline(Boolean(answer.state?.players?.includes(bot)));
        const parsed = parseStatusLine(answer.state?.status);
        // Skill runs report progress in `TaskManager`; free-text runs only in the
        // agent loop ("thinking step 3/40"). Keep `since` across step changes so
        // the elapsed clock measures the task, not the current step.
        const activity = liveActivity(answer.state?.status, answer.state?.agent);
        setLive((previous) => (activity ? { text: activity, since: previous?.since ?? Date.now() } : null));
        const result = parsed.last;
        if (result && result !== lastResult.current) {
          lastResult.current = result;
          push("agent", shortResult(result));
        }
      })();
    }, 10_000);
    return () => clearInterval(timer);
  }, [call, push, session]);

  useEffect(() => {
    messagesRef.current?.scrollTo({ top: messagesRef.current.scrollHeight, behavior: "smooth" });
  }, [messages, busy]);

  const waitForBot = useCallback(
    async (bot: string): Promise<string | null> => {
      const deadline = Date.now() + 45_000;
      while (Date.now() < deadline) {
        await new Promise((resolve) => setTimeout(resolve, 1500));
        const { answer } = await call({}, "GET");
        if (answer.ok) {
          setState(answer.state ?? null);
          setOnline(Boolean(answer.state?.players?.includes(bot)));
          if (answer.state?.players?.includes(bot)) return answer.state.status ?? "";
        }
      }
      return null;
    },
    [call],
  );

  const parsedAddress = parseEntryAddress(address, portOverride ? Number(portOverride) : null);
  const hostBlocked =
    freeHosts.length > 0 &&
    parsedAddress.ok &&
    !freeHosts.includes(parsedAddress.value.host.toLowerCase());

  const connect = useCallback(async () => {
    setError(null);
    const parsed = parseEntryAddress(address, portOverride ? Number(portOverride) : null);
    if (!parsed.ok) {
      setError(
        parsed.error === "invalid_port"
          ? "Der Port muss eine Zahl zwischen 1 und 65535 sein."
          : "Die Adresse sieht nicht richtig aus. Beispiel: mc.example.com",
      );
      return;
    }
    if (serverMode === "foreign") {
      setError(
        "Für Server ohne unsere Mod brauchen wir einen echten Minecraft-Account (Microsoft-Login) — " +
          "der Client-Agent ist noch Beta. Heute sofort nutzbar: eigener Server mit Mod + RCON.",
      );
      return;
    }
    if (!password) {
      setNeedPassword(true);
      setError(
        "Fast fertig: Für die Steuerung fehlt noch das Server-Passwort (RCON). " +
          "Es steht in der server.properties deines Servers bei rcon.password — " +
          "bei gemieteten Servern im Verwaltungs-Panel unter „RCON“. " +
          "Das Feld ist jetzt unten eingeblendet.",
      );
      setTimeout(() => passwordRef.current?.focus(), 50);
      return;
    }
    if (token) {
      await loginWithToken(token);
      // The badge only exists for a signed-in account; ask again after login.
      void loadAccount();
    }
    const clean = cleanTask(task);
    setBusy("verbinde…");
    const { status, answer } = await call({
      action: "connect",
      host: parsed.value.host,
      port: parsed.value.rconPort,
      password,
      bot: DEFAULT_BOT,
      role,
    });
    if (status === 401 || status === 503) {
      setBusy(null);
      setNeedToken(true);
      setError("Zum Steuern fehlt der Zugangscode dieses Servers.");
      return;
    }
    if (!answer.ok) {
      setBusy(null);
      const message = plainError(answer.error, answer.detail);
      setError(message);
      setNeedsPlan(needsUpgrade(answer.error, status));
      if (answer.error?.startsWith("connect failed") || answer.error === "unreachable") setNeedPort(true);
      push("agent", message);
      return;
    }

    setNeedsPlan(false);
    setSession(answer.session ?? null);
    setState(answer.state ?? null);
    // A bound tier (specialist) runs its own role even without an explicit pick.
    if (answer.session?.role) setRole(answer.session.role);
    setPassword("");
    // A failed attempt happened in the form, not in this conversation.
    setMessages([]);
    if (clean) push("user", clean);
    push("agent", `Verbunden mit ${parsed.value.address}. Ich spawne ${DEFAULT_BOT} …`);

    setBusy("spawne Bot…");
    const spawn = await call({ action: "spawn" });
    if (!spawn.answer.ok) {
      setBusy(null);
      const message = plainError(spawn.answer.error, spawn.answer.detail);
      setError(message);
      push("agent", message);
      return;
    }
    push("agent", "Bot startet, ich warte bis er auf dem Server ist …");

    setBusy("warte auf Server…");
    const statusLine = await waitForBot(answer.session?.bot ?? DEFAULT_BOT);
    if (statusLine === null) {
      setBusy(null);
      const hint = "Der Bot ist nach 45 Sekunden nicht angekommen. Läuft der Server auf 26.4, ist RCON aktiv und steht der Bot auf der Whitelist?";
      setError(hint);
      push("agent", hint);
      return;
    }
    // Only *new* task results belong in the chat; an old one is history.
    lastResult.current = parseStatusLine(statusLine).last;
    push("agent", `${answer.session?.bot ?? DEFAULT_BOT} ist online.`);
    setBusy(null);

    if (!clean) {
      push("agent", "Sag mir, was ich tun soll — zum Beispiel „fäll 10 Bäume und bring das Holz in die Kiste am Spawn“.");
      return;
    }
    setBusy("starte Aufgabe…");
    const run = await call({ action: "task", task: clean });
    setBusy(null);
    if (run.answer.quota) setQuota(run.answer.quota);
    if (run.answer.ok) {
      setTask("");
      push("agent", run.answer.output?.trim() || "Aufgabe gestartet.");
    } else {
      const message = plainError(run.answer.error, run.answer.detail);
      setError(message);
      push("agent", message);
    }
  }, [address, call, loadAccount, password, portOverride, push, role, task, token, waitForBot]);

  const send = useCallback(async () => {
    const clean = cleanTask(task);
    if (!clean || busy) return;
    setError(null);
    push("user", clean);
    setTask("");
    setBusy("Aufgabe läuft…");
    const { answer } = await call({ action: "task", task: clean });
    setBusy(null);
    if (answer.quota) setQuota(answer.quota);
    if (answer.ok) {
      setNeedsPlan(false);
      push("agent", answer.output?.trim() || "Aufgabe gestartet.");
    } else {
      const message = plainError(answer.error, answer.detail);
      setError(message);
      setNeedsPlan(needsUpgrade(answer.error, 200));
      push("agent", message);
      setTask(clean);
    }
  }, [busy, call, push, task]);

  const stopSession = useCallback(async () => {
    await call({}, "DELETE");
    setSession(null);
    setState(null);
    setOnline(false);
    setMessages([]);
    setDrawer(false);
    setAddress("");
    setPing({ state: "idle" });
    lastResult.current = null;
  }, [call]);

  const switchRole = useCallback(
    async (id: string) => {
      const previous = role;
      setRole(id);
      if (!session) return;
      const { answer } = await call({ action: "role", role: id });
      if (answer.ok) {
        setState(answer.state ?? null);
        push("agent", `Rolle: ${roles.find((entry) => entry.id === id)?.displayName ?? id}.`);
      } else {
        setRole(previous);
        push("agent", plainError(answer.error, answer.detail));
      }
    },
    [call, push, role, roles, session],
  );

  const stopTask = useCallback(async () => {
    setBusy("stoppe…");
    const { answer } = await call({ action: "stop" });
    setBusy(null);
    setLive(null);
    if (answer.ok) push("agent", "Angehalten. Sag mir, was als Nächstes passieren soll.");
    else {
      const message = plainError(answer.error, answer.detail);
      setError(message);
      push("agent", message);
    }
  }, [call, push]);

  const statusText = busy ? busy : session ? (online ? "online" : "verbinde…") : "bereit";
  const statusTone = busy ? "bg-accent" : session ? (online ? "bg-ok" : "bg-warn") : "bg-[var(--status-idle)]";
  const chat = session !== null;
  const quotaText = quota
    ? quota.remaining === null
      ? `${quota.label} · unbegrenzt`
      : `${quota.label} · ${quota.used}/${quota.limit} Aufgaben`
    : null;

  return (
    <div className="flex h-[100dvh] min-h-0 flex-col bg-bg">
      <header className="flex h-14 flex-none items-center justify-between gap-3 border-b border-line bg-surface/95 px-4 sm:px-6">
        <div className="flex min-w-0 items-center gap-2.5">
          <span className="grid h-7 w-7 flex-none place-items-center rounded-[7px] bg-fg text-bg">
            <Boxes size={15} strokeWidth={2} />
          </span>
          <div className="min-w-0 leading-tight">
            <p className="text-[13px] font-semibold tracking-[-0.01em]">Blockmate</p>
            <p className="truncate text-[10.5px] text-muted">
              {chat ? (session?.host ?? "") : "Minecraft-Agent"}
            </p>
          </div>
        </div>
        <div className="flex items-center gap-2">
          <span className="inline-flex items-center gap-1.5 text-[11.5px] text-muted">
            <span className={`h-1.5 w-1.5 rounded-full ${statusTone}`} />
            {statusText}
          </span>
          <ThemeToggle />
          <button
            type="button"
            onClick={() => setDrawer(true)}
            className="inline-flex h-8 items-center gap-1.5 rounded-[8px] border border-line bg-surface px-2.5 text-[12px] text-muted transition-colors hover:bg-surface-2 hover:text-fg"
            data-testid="open-details"
          >
            <PanelRightOpen size={14} strokeWidth={1.8} /> Details
          </button>
        </div>
      </header>

      {!chat ? (
        <main className="flex min-h-0 flex-1 justify-center overflow-y-auto px-4 py-8 sm:py-16">
          <div className="w-full max-w-[560px]">
            <h1 className="text-[24px] font-semibold tracking-[-0.02em] sm:text-[28px]">Dein Agent für deinen Server</h1>
            <p className="mt-2 text-[13px] leading-relaxed text-muted">
              Server-Adresse eintragen, sagen was er tun soll — Blockmate verbindet sich und legt los.
            </p>

            <div className="mt-6 flex flex-col gap-4 rounded-[10px] border border-line bg-surface p-4 sm:p-5">
              <div className="flex flex-wrap gap-2" role="tablist" aria-label="Server-Typ">
                <button
                  type="button"
                  role="tab"
                  aria-selected={serverMode === "own"}
                  onClick={() => setServerMode("own")}
                  className={`rounded-full border px-3 py-1 text-[12px] ${
                    serverMode === "own"
                      ? "border-accent bg-accent-soft font-medium text-accent"
                      : "border-line text-muted hover:text-fg"
                  }`}
                >
                  Eigener Server
                </button>
                <button
                  type="button"
                  role="tab"
                  aria-selected={serverMode === "foreign"}
                  onClick={() => setServerMode("foreign")}
                  className={`rounded-full border px-3 py-1 text-[12px] ${
                    serverMode === "foreign"
                      ? "border-accent bg-accent-soft font-medium text-accent"
                      : "border-line text-muted hover:text-fg"
                  }`}
                >
                  Fremder Server <span className="text-[10.5px]">Beta</span>
                </button>
              </div>
              {serverMode === "foreign" ? (
                <p className="rounded-[8px] border border-line bg-surface-2 p-3 text-[11.5px] leading-snug text-muted">
                  Auf fremden Servern läuft Blockmate als echter Minecraft-Client — ohne Mod und ohne RCON.
                  Dafür ist ein Microsoft-Login nötig, den wir noch nicht freigeschaltet haben (Beta).
                  Dein eigener Server geht sofort: Mod installieren, RCON aktivieren, fertig.
                </p>
              ) : null}
              <label className="flex flex-col gap-1.5">
                <span className="eyebrow">Server-Adresse</span>
                <Input
                  value={address}
                  onChange={(event) => setAddress(event.target.value)}
                  placeholder="mc.example.com"
                  autoComplete="off"
                  autoCapitalize="none"
                  spellCheck={false}
                  data-testid="entry-address"
                  aria-invalid={Boolean(error)}
                />
                <span className="flex flex-wrap items-center gap-x-3 gap-y-1 text-[11px] text-muted">
                  <span>Wo finde ich das? Minecraft → Mehrspieler → dein Server; die Adresse steht dort.</span>
                  <button
                    type="button"
                    className="text-accent underline-offset-2 hover:underline"
                    onClick={() => setAddress("mc.kai.gg")}
                  >
                    mc.kai.gg ausprobieren
                  </button>
                </span>
                <span className="flex min-h-[16px] items-center gap-1.5 text-[11px] text-muted" data-testid="entry-ping">
                  {ping.state === "checking" ? (
                    <>
                      <Loader2 size={11} className="animate-spin" /> prüfe Server …
                    </>
                  ) : ping.state === "online" ? (
                    <>
                      <span className="h-1.5 w-1.5 rounded-full bg-ok" />
                      online{ping.version ? ` · ${ping.version}` : ""}
                      {ping.players ? ` · ${ping.players} Spieler` : ""}
                    </>
                  ) : ping.state === "offline" ? (
                    <>
                      <span className="h-1.5 w-1.5 rounded-full bg-warn" /> {ping.text}
                    </>
                  ) : (
                    " "
                  )}
                </span>
                {hostBlocked ? (
                  <span className="text-[11px] leading-snug text-warn" data-testid="entry-blocked">
                    Dieser Server gehört nicht zu den freigeschalteten. Trag die Adresse deines eigenen
                    Servers ein — dort richten wir Blockmate in 2 Minuten ein.
                  </span>
                ) : null}
              </label>

              <label className="flex flex-col gap-1.5">
                <span className="eyebrow">Was soll er tun?</span>
                <textarea
                  value={task}
                  onChange={(event) => setTask(event.target.value)}
                  onKeyDown={(event) => {
                    if (event.key === "Enter" && !event.shiftKey) {
                      event.preventDefault();
                      void connect();
                    }
                  }}
                  rows={3}
                  placeholder="z. B. „fäll 10 Bäume und bring das Holz in die Kiste am Spawn“"
                  className="w-full resize-none rounded-[8px] border border-line bg-surface px-2.5 py-2 text-[13px] leading-relaxed text-fg outline-none transition-colors placeholder:text-placeholder hover:border-line-strong focus:border-accent focus:ring-2 focus:ring-accent-soft"
                  data-testid="entry-task"
                />
              </label>

              {needPassword ? (
                <div className="flex flex-col gap-1.5 rounded-[8px] bg-surface-2 px-2.5 py-2" data-testid="entry-password-row">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="text-[11.5px] text-muted">Server-Passwort (RCON)</span>
                    <Input
                      ref={passwordRef}
                      type="password"
                      value={password}
                      onChange={(event) => setPassword(event.target.value)}
                      onKeyDown={(event) => {
                        if (event.key === "Enter") void connect();
                      }}
                      placeholder="••••••••"
                      className="h-8 w-full flex-1 sm:w-auto"
                      data-testid="entry-password"
                      autoComplete="off"
                    />
                    <button
                      type="button"
                      onClick={() => setShowPasswordHelp((value) => !value)}
                      className="text-[11px] text-accent underline-offset-2 hover:underline"
                    >
                      Wo finde ich das?
                    </button>
                  </div>
                  {showPasswordHelp ? (
                    <p className="text-[11px] leading-snug text-muted">
                      In der <span className="font-mono">server.properties</span> deines Servers:{" "}
                      <span className="font-mono">enable-rcon=true</span> und{" "}
                      <span className="font-mono">rcon.password=…</span>. Der Port steht in{" "}
                      <span className="font-mono">rcon.port</span> (Standard 25575). Nach dem Start des Servers neu einlesen lassen.
                    </p>
                  ) : null}
                </div>
              ) : null}

              {needPort ? (
                <div className="flex flex-wrap items-center gap-2 rounded-[8px] bg-surface-2 px-2.5 py-2" data-testid="entry-port-row">
                  <span className="text-[11.5px] text-muted">RCON-Port</span>
                  <Input
                    value={portOverride}
                    onChange={(event) => setPortOverride(event.target.value.replace(/[^0-9]/g, ""))}
                    placeholder="25575"
                    inputMode="numeric"
                    className="h-8 w-[96px] font-mono"
                    data-testid="entry-port"
                  />
                  <span className="text-[11px] text-muted">
                    nur nötig, wenn dein Server einen eigenen Port hat
                  </span>
                </div>
              ) : null}

              {needToken ? (
                <div className="flex flex-wrap items-center gap-2 rounded-[8px] bg-surface-2 px-2.5 py-2" data-testid="entry-token-row">
                  <span className="text-[11.5px] text-muted">Zugangscode</span>
                  <Input
                    type="password"
                    value={token}
                    onChange={(event) => setToken(event.target.value)}
                    placeholder="AIBRAIN_WEB_TOKEN"
                    className="h-8 w-full flex-1 sm:w-auto"
                    data-testid="entry-token"
                    autoComplete="off"
                  />
                </div>
              ) : null}

              {error ? (
                <p className="text-[12px] leading-snug text-danger" role="alert" data-testid="entry-error">
                  {error}
                </p>
              ) : null}

              {needsPlan ? (
                <Link
                  href="/preise"
                  className="inline-flex items-center gap-1 text-[12px] font-medium text-accent underline-offset-2 hover:underline"
                  data-testid="entry-plans-link"
                >
                  Tarife ansehen
                  <ExternalLink size={12} />
                </Link>
              ) : null}

              <Button
                variant="primary"
                onClick={() => void connect()}
                disabled={busy !== null || !address.trim()}
                className="h-10 w-full"
                data-testid="entry-submit"
              >
                {busy ? <Loader2 size={15} className="animate-spin" /> : <Plug size={15} strokeWidth={1.8} />}
                {busy ?? "Agent starten"}
              </Button>

              <div className="flex flex-wrap items-center justify-between gap-2">
                <button
                  type="button"
                  onClick={() => setDrawer(true)}
                  className="inline-flex items-center gap-1 text-[11.5px] text-muted transition-colors hover:text-fg"
                  data-testid="entry-advanced"
                >
                  Erweitert <ChevronDown size={12} />
                </button>
                {quotaText ? <span className="text-[11px] text-muted">{quotaText}</span> : null}
              </div>
            </div>

            <p className="mt-4 text-[11.5px] leading-snug text-muted">
              Du brauchst nichts auf deinem eigenen PC zu installieren. Auf deinem Server muss Blockmate
              einmalig eingerichtet sein (Mod + RCON); auf fremden Servern übernimmt das unser Client-Agent.
            </p>

            <div className="mt-6 border-t border-line pt-3">
              <LegalFooter compact />
            </div>
          </div>
        </main>
      ) : (
        <main className="mx-auto flex min-h-0 w-full max-w-[760px] flex-1 flex-col">
          <div ref={messagesRef} className="flex min-h-0 flex-1 flex-col gap-3 overflow-y-auto px-4 py-5" data-testid="entry-messages">
            {messages.map((message) =>
              message.role === "agent" ? (
                <div key={message.id} className="flex max-w-[92%] flex-col gap-1 sm:max-w-[80%]">
                  <div className="whitespace-pre-wrap break-words rounded-[10px] rounded-tl-[4px] border border-line bg-surface px-3 py-2 text-[13px] leading-relaxed text-fg">
                    {message.text}
                  </div>
                  <span className="text-[10.5px] text-muted">Blockmate · {message.at}</span>
                </div>
              ) : (
                <div key={message.id} className="ml-auto flex max-w-[92%] flex-col items-end gap-1 sm:max-w-[80%]">
                  <div className="whitespace-pre-wrap break-words rounded-[10px] rounded-tr-[4px] bg-accent-soft px-3 py-2 text-[13px] leading-relaxed text-fg">
                    {message.text}
                  </div>
                  <span className="text-[10.5px] text-muted">{message.at}</span>
                </div>
              ),
            )}
            {busy ? (
              <div className="flex items-center gap-2 text-[12px] text-muted" data-testid="entry-progress">
                <span className="flex gap-0.5">
                  <span className="h-1 w-1 animate-pulse rounded-full bg-muted" />
                  <span className="h-1 w-1 animate-pulse rounded-full bg-muted [animation-delay:150ms]" />
                  <span className="h-1 w-1 animate-pulse rounded-full bg-muted [animation-delay:300ms]" />
                </span>
                {busy}
              </div>
            ) : null}
          </div>

          {needsPlan ? (
            <div className="flex-none border-t border-line bg-surface px-4 py-2" data-testid="entry-plan-hint">
              <div className="mx-auto flex w-full max-w-[760px] flex-wrap items-center justify-between gap-2 text-[11.5px] text-muted">
                <span>Das geht mit deinem aktuellen Tarif nicht.</span>
                <Link href="/preise" className="inline-flex items-center gap-1 font-medium text-accent underline-offset-2 hover:underline">
                  Tarife ansehen
                  <ExternalLink size={12} />
                </Link>
              </div>
            </div>
          ) : null}

          {live ? (
            <div className="flex-none border-t border-line bg-surface-2 px-4 py-1.5" data-testid="entry-live-task">
              <div className="mx-auto flex w-full max-w-[760px] items-center gap-2 text-[11.5px] text-muted">
                <span className="h-1.5 w-1.5 flex-none animate-pulse rounded-full bg-accent" />
                <span className="min-w-0 flex-1 truncate font-mono" title={live.text} data-testid="entry-live-text">
                  {live.text}
                </span>
                <span className="flex-none tabular-nums" data-testid="entry-live-time">
                  {elapsed(live.since)}
                </span>
                <Button
                  variant="ghost"
                  size="sm"
                  className="flex-none"
                  onClick={() => void stopTask()}
                  disabled={busy !== null}
                  data-testid="entry-stop"
                >
                  Stopp
                </Button>
              </div>
            </div>
          ) : null}

          <div className="flex-none border-t border-line bg-surface px-3 pb-[max(0.75rem,env(safe-area-inset-bottom))] pt-3">
            <div className="mx-auto flex w-full max-w-[760px] items-end gap-2">
              <textarea
                value={task}
                onChange={(event) => setTask(event.target.value)}
                onKeyDown={(event) => {
                  if (event.key === "Enter" && !event.shiftKey) {
                    event.preventDefault();
                    void send();
                  }
                }}
                rows={1}
                placeholder="Was soll er als Nächstes tun?"
                className="max-h-32 min-h-[40px] w-full resize-none rounded-[8px] border border-line bg-surface px-3 py-2.5 text-[13px] leading-snug text-fg outline-none transition-colors placeholder:text-placeholder focus:border-accent focus:ring-2 focus:ring-accent-soft"
                data-testid="chat-input"
                disabled={busy !== null}
              />
              <Button
                variant="primary"
                onClick={() => void send()}
                disabled={busy !== null || !task.trim()}
                className="h-10 w-10 flex-none p-0"
                aria-label="Senden"
                data-testid="chat-send"
              >
                {busy ? <Loader2 size={16} className="animate-spin" /> : <ArrowUp size={16} strokeWidth={2} />}
              </Button>
            </div>
          </div>
        </main>
      )}

      {drawer ? (
        <div className="fixed inset-0 z-40 flex justify-end">
          <button type="button" aria-label="Details schließen" className="absolute inset-0 bg-[var(--overlay)]" onClick={() => setDrawer(false)} />
          <aside
            className="relative flex h-full w-[360px] max-w-[92vw] flex-col overflow-y-auto border-l border-line bg-surface"
            data-testid="entry-drawer"
          >
            <div className="flex h-14 flex-none items-center justify-between border-b border-line px-4">
              <p className="text-[13px] font-semibold">Details</p>
              <button
                type="button"
                onClick={() => setDrawer(false)}
                className="grid h-8 w-8 place-items-center rounded-[7px] text-muted transition-colors hover:bg-surface-2 hover:text-fg"
                aria-label="Schließen"
              >
                <X size={15} />
              </button>
            </div>

            <div className="flex flex-col gap-5 p-4">
              <section className="flex flex-col gap-2">
                <p className="eyebrow">Session</p>
                {session ? (
                  <dl className="grid grid-cols-[86px_minmax(0,1fr)] gap-x-2 gap-y-1.5 text-[12px]">
                    <dt className="text-muted">RCON</dt>
                    <dd className="truncate font-mono">{session.host}:{session.port}</dd>
                    <dt className="text-muted">Bot</dt>
                    <dd>{session.bot}</dd>
                    <dt className="text-muted">Spieler</dt>
                    <dd className="truncate">{state?.players ?? "–"}</dd>
                    <dt className="text-muted">Position</dt>
                    <dd className="font-mono">{parseStatusLine(state?.status).pos ?? "–"}</dd>
                  </dl>
                ) : (
                  <p className="text-[12px] text-muted">Noch keine Verbindung.</p>
                )}
              </section>

              <section className="flex flex-col gap-2">
                <p className="eyebrow">Rolle</p>
                <select
                  value={role}
                  onChange={(event) => void switchRole(event.target.value)}
                  className="h-9 w-full rounded-[8px] border border-line bg-surface px-2 text-[12.5px] text-fg outline-none focus:border-accent disabled:opacity-60"
                  data-testid="entry-role"
                  disabled={!session}
                >
                  <option value="" disabled={Boolean(quota?.boundRole)}>
                    Alleskönner
                  </option>
                  {roles
                    .filter((entry) => entry.id !== "allrounder")
                    .map((entry) => (
                      <option
                        key={entry.id}
                        value={entry.id}
                        disabled={Boolean(quota?.boundRole) && quota?.boundRole !== entry.id}
                      >
                        {entry.displayName}
                      </option>
                    ))}
                </select>
                {quota?.boundRole ? (
                  <p className="text-[11px] leading-snug text-muted" data-testid="entry-role-bound">
                    Dein Tarif umfasst nur „
                    {roles.find((entry) => entry.id === quota.boundRole)?.displayName ?? quota.boundRole}“.
                  </p>
                ) : null}
              </section>

              {!session ? (
                <section className="flex flex-col gap-2">
                  <p className="eyebrow">Zugang</p>
                  <label className="flex flex-col gap-1">
                    <span className="text-[11px] text-muted">RCON-Port (optional)</span>
                    <Input
                      value={portOverride}
                      onChange={(event) => setPortOverride(event.target.value.replace(/[^0-9]/g, ""))}
                      placeholder="automatisch"
                      inputMode="numeric"
                      className="h-8 font-mono"
                    />
                  </label>
                  <label className="flex flex-col gap-1">
                    <span className="text-[11px] text-muted">Zugangscode (nur wenn verlangt)</span>
                    <Input
                      type="password"
                      value={token}
                      onChange={(event) => setToken(event.target.value)}
                      placeholder="AIBRAIN_WEB_TOKEN"
                      className="h-8"
                      autoComplete="off"
                    />
                  </label>
                </section>
              ) : null}

              <section className="flex flex-col gap-2">
                <p className="eyebrow">Mehr</p>
                <Link
                  href="/connect"
                  className="inline-flex h-9 items-center justify-between gap-2 rounded-[8px] border border-line bg-surface px-3 text-[12.5px] text-fg transition-colors hover:bg-surface-2"
                  data-testid="entry-open-console"
                >
                  Erweiterte Konsole (Rollen, Schnellstart, Protokoll)
                  <ExternalLink size={13} className="text-muted" />
                </Link>
                {session ? (
                  <Button variant="danger" onClick={() => void stopSession()} className="h-9">
                    Session beenden
                  </Button>
                ) : null}
              </section>

              <p className="text-[11px] leading-snug text-muted">
                RCON aktivieren: <span className="font-mono">enable-rcon=true</span>,{" "}
                <span className="font-mono">rcon.password</span> setzen, Server neu starten. Der Agent braucht Minecraft 26.4.
              </p>
            </div>
          </aside>
        </div>
      ) : null}
    </div>
  );
}
