"use client";

import { ArrowUp, Boxes, ExternalLink, Loader2, PanelRightOpen, Play, X } from "lucide-react";
import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";

import { LegalFooter } from "@/components/legal-footer";
import { ThemeToggle } from "@/components/theme-toggle";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { loginWithToken } from "@/lib/client-auth";
import { describeError } from "@/lib/error-text";
import { type AgentLogLine, activityText, agentLogLine, cleanTask, clientPhase, parseEntryAddress, plainDisconnect, RUN_STORAGE_KEY, shouldResumeRun, clockTime } from "@/lib/entry";

/**
 * WEB-8: der Ein-Feld-Einstieg — heute über den Client-Agenten (CON-3).
 *
 * Sichtbar beim Start: Microsoft-Anmeldung (einmal), Server-Adresse, Aufgabe.
 * Danach ist die Seite ein Chat. Kein Port-, RCON- oder Token-Feld; Details
 * stehen im Drawer, der Zugangscode erscheint nur, wenn der Server ihn verlangt.
 */

type Quota = { label: string; used: number; limit: number | null; remaining: number | null };
type Account = { name: string; uuid?: string };
type Phase = "connecting" | "play" | "disconnected";
type StatusTask = { text: string; status: string; active: boolean; startedAt: number | null };
type ClientStatus = {
  ok: boolean;
  running: boolean;
  exited?: boolean;
  server?: string;
  account?: string;
  startedAt?: number;
  api?: boolean;
  connection?: { phase?: string; lastDisconnect?: { reason?: string } | null } | null;
  state?: { inGame?: boolean; name?: string; pos?: number[]; health?: number; detail?: string } | null;
  task?: StatusTask | null;
  /** UX-4: Aufgabe(n), die auf den freien Agenten warten. */
  queue?: string[];
  lines?: { i: number; at: number; text: string }[];
  next?: number;
};
type Run = { server: string; account: string; startedAt?: number };
type Msg = { id: number; role: "agent" | "user"; text: string; at: string; kind?: AgentLogLine["kind"] };
type Ping =
  | { state: "idle" }
  | { state: "checking" }
  | { state: "online"; version: string | null; players: string | null }
  | { state: "offline"; text: string };

let msgId = 0;

function stamp(at?: number): string {
  return clockTime(at);
}

function elapsed(since: number): string {
  const total = Math.max(0, Math.floor((Date.now() - since) / 1000));
  return `${String(Math.floor(total / 60)).padStart(2, "0")}:${String(total % 60).padStart(2, "0")}`;
}

function plainError(code: string | undefined, detail: string | undefined): string {
  if (!code) return detail ?? "Etwas ist schiefgelaufen. Bitte noch einmal versuchen.";
  if (code === "invalid_server" || code === "invalid_address" || code === "invalid_target") {
    return "Die Adresse sieht nicht richtig aus. Beispiel: mc.example.com oder mc.example.com:25566.";
  }
  if (code === "invalid_port") return "Der Port muss eine Zahl zwischen 1 und 65535 sein.";
  if (code === "unreachable" || code === "dns_failed") return "Der Server ist nicht erreichbar. Stimmt die Adresse?";
  if (code === "server_not_whitelisted") return "Dieser Server ist im Free-Tarif noch nicht freigeschaltet.";
  if (code === "login_required") return "Bitte zuerst mit Microsoft anmelden.";
  if (code === "token_expired") return "Die Anmeldung ist abgelaufen — bitte erneut mit Microsoft anmelden.";
  if (code === "unauthorized" || code === "web_token_not_configured") return "Zugangscode fehlt oder ist falsch.";
  return detail ?? describeError(code, detail);
}

export function EntryClient() {
  const [address, setAddress] = useState("");
  const [freeHosts, setFreeHosts] = useState<string[]>([]);
  const [account, setAccount] = useState<Account | null>(null);
  const [login, setLogin] = useState<{ id: string; userCode: string; verificationUri: string } | null>(null);
  const [loginError, setLoginError] = useState<string | null>(null);
  const [task, setTask] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [needToken, setNeedToken] = useState(false);
  const [token, setToken] = useState("");
  const [busy, setBusy] = useState<string | null>(null);
  const [messages, setMessages] = useState<Msg[]>([]);
  const [run, setRun] = useState<Run | null>(null);
  const [idleRun, setIdleRun] = useState<Run | null>(null);
  const [status, setStatus] = useState<ClientStatus | null>(null);
  const [queued, setQueued] = useState<string[]>([]);
  const [ping, setPing] = useState<Ping>({ state: "idle" });
  const [drawer, setDrawer] = useState(false);
  const [quotaText, setQuotaText] = useState<string | null>(null);
  const lastLine = useRef(0);
  const playSeen = useRef(false);
  const messagesRef = useRef<HTMLDivElement | null>(null);
  const tokenRef = useRef<HTMLInputElement | null>(null);

  const push = useCallback((role: Msg["role"], text: string, at?: number, kind?: AgentLogLine["kind"]) => {
    setMessages((all) => {
      const last = all[all.length - 1];
      // C3: `[agent] final:` und `PASS:` beschreiben dieselbe Sache und kommen
      // in derselben Millisekunde — zwei Blasen für ein Ergebnis verwirren.
      if (last && last.role === role && last.text === text) return all;
      if (kind === "result" && last?.kind === "final") return [...all.slice(0, -1), { id: (msgId += 1), role, text, at: stamp(at), kind }];
      return [...all, { id: (msgId += 1), role, text, at: stamp(at), kind }];
    });
  }, []);

  const authHeader = useCallback((): Record<string, string> => (token ? { "x-aibrain-token": token } : {}), [token]);

  /* ---------------------------------------------------------------- Anmeldung */

  useEffect(() => {
    void fetch("/api/agent/login", { cache: "no-store" })
      .then((response) => response.json())
      .then((data: { account?: Account | null }) => {
        if (data.account) setAccount(data.account);
      })
      .catch(() => undefined);
    void fetch("/api/quota", { cache: "no-store" })
      .then((response) => (response.ok ? response.json() : null))
      .then((data: { ok?: boolean; quota?: Quota | null } | null) => {
        if (!data?.ok || !data.quota) return;
        const quota = data.quota;
        setQuotaText(
          quota.remaining === null ? `${quota.label} · unbegrenzt` : `${quota.label} · ${quota.used}/${quota.limit} Aufgaben`,
        );
      })
      .catch(() => undefined);
    void fetch("/api/defaults", { cache: "no-store" })
      .then((response) => response.json())
      .then((data: { freeHosts?: string[] }) => setFreeHosts(data.freeHosts ?? []))
      .catch(() => undefined);
  }, []);

  // Ein Lauf übernimmt die Seite nur, wenn er gerade arbeitet oder aus diesem
  // Tab stammt (Reload). Ein beendeter Lauf eines früheren Besuchers erscheint
  // als Zeile, nicht als Chat — die Startseite bleibt der Einstieg (WEB-8 AC1).
  useEffect(() => {
    const own = typeof window === "undefined" ? null : window.sessionStorage.getItem(RUN_STORAGE_KEY);
    void fetch("/api/agent/status", { cache: "no-store" })
      .then((response) => (response.ok ? response.json() : null))
      .then((data: ClientStatus | null) => {
        if (!data?.ok || !data.running || !data.server) return;
        const info: Run = { server: data.server, account: data.account ?? "", startedAt: data.startedAt };
        if (!shouldResumeRun(data, own)) {
          setIdleRun(info);
          setAddress((current) => current || info.server);
          return;
        }
        setRun(info);
        // Kein „Bin auf …"-Gruß für einen Lauf, der schon vor dem Reload lief.
        if (clientPhase(data.connection) === "play") playSeen.current = true;
        push("agent", `Der Client für ${data.server} läuft noch. Ich lese den Stand ein …`);
      })
      .catch(() => undefined);
  }, [push]);

  function continueRun() {
    if (!idleRun) return;
    setRun(idleRun);
    setIdleRun(null);
    playSeen.current = true;
    if (typeof window !== "undefined") window.sessionStorage.setItem(RUN_STORAGE_KEY, String(idleRun.startedAt ?? ""));
    push("agent", `Der Client für ${idleRun.server} läuft noch. Ich lese den Stand ein …`);
  }

  async function startLogin() {
    setLoginError(null);
    const response = await fetch("/api/agent/login", { method: "POST" });
    const data = (await response.json()) as {
      ok: boolean;
      id?: string;
      userCode?: string;
      verificationUri?: string;
      detail?: string;
    };
    if (!data.ok || !data.id) {
      setLoginError(data.detail ?? "Microsoft-Login ist noch nicht eingerichtet.");
      return;
    }
    setLogin({ id: data.id, userCode: data.userCode ?? "", verificationUri: data.verificationUri ?? "https://microsoft.com/link" });
  }

  async function importLauncher(file: File) {
    setLoginError(null);
    const text = await file.text();
    const response = await fetch("/api/agent/import", {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ text }),
    });
    const data = (await response.json()) as { ok: boolean; account?: Account; detail?: string };
    if (!data.ok || !data.account) {
      setLoginError(data.detail ?? "Import fehlgeschlagen — bitte die accounts.json des Launchers wählen.");
      return;
    }
    setAccount(data.account);
  }

  useEffect(() => {
    if (!login) return;
    const timer = setInterval(async () => {
      const response = await fetch(`/api/agent/login?id=${login.id}`, { cache: "no-store" });
      const data = (await response.json()) as { state?: string; account?: Account; detail?: string };
      if (data.state === "done" && data.account) {
        setAccount(data.account);
        setLogin(null);
        setLoginError(null);
      } else if (data.state === "expired" || data.state === "error") {
        setLoginError(data.detail ?? "Login abgelaufen — bitte noch einmal starten.");
        setLogin(null);
      }
    }, 5000);
    return () => clearInterval(timer);
  }, [login]);

  /* ---------------------------------------------------------------- Adresse */

  useEffect(() => {
    if (run) return;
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
        headers: { "content-type": "application/json", ...authHeader() },
        body: JSON.stringify({ address }),
      })
        .then(async (response) => ({
          status: response.status,
          body: (await response.json().catch(() => null)) as null | {
            ok: boolean;
            error?: string;
            status?: { online: boolean; version?: string | null; players?: { online: number; max: number } | null };
          },
        }))
        .then(({ status: code, body }) => {
          if (code === 401 || code === 503) return setPing({ state: "idle" });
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
  }, [address, authHeader, run]);

  /* ---------------------------------------------------------------- Chat-Poll */

  const sendTask = useCallback(
    async (text: string): Promise<{ ok: boolean; queued?: boolean; position?: number }> => {
      const response = await fetch("/api/agent/task", {
        method: "POST",
        headers: { "content-type": "application/json", ...authHeader() },
        body: JSON.stringify({ task: text }),
      });
      if (response.status === 401) {
        setNeedToken(true);
        push("agent", "Dafür brauche ich den Zugangscode — er erscheint unten.");
        return { ok: false };
      }
      const data = (await response.json().catch(() => ({}))) as {
        ok?: boolean;
        detail?: string;
        error?: string;
        queued?: boolean;
        position?: number;
      };
      if (!data.ok) {
        push("agent", data.detail ?? plainError(data.error, undefined));
        return { ok: false };
      }
      return { ok: true, queued: data.queued === true, position: data.position };
    },
    [authHeader, push],
  );

  useEffect(() => {
    if (!run) return;
    let cancelled = false;

    const tick = async () => {
      const response = await fetch(`/api/agent/status?from=${lastLine.current}`, { cache: "no-store" });
      if (cancelled) return;
      if (response.status === 401) {
        setNeedToken(true);
        return;
      }
      const data = (await response.json().catch(() => null)) as ClientStatus | null;
      if (!data?.ok || cancelled) return;

      if (!data.running) {
        setRun(null);
        setStatus(null);
        setQueued([]);
        push("agent", data.exited ? "Der Client ist beendet. Sag mir, wenn ich neu starten soll." : "Der Client läuft nicht mehr.");
        return;
      }

      // Der Server ist die Wahrheit: was wartet, wartet auch nach einem Reload.
      setQueued(data.queue ?? []);

      // Ein anderer Operator (oder ein Reload auf einem zweiten Gerät) hat einen
      // neuen Lauf gestartet: nicht dessen Protokoll als eigenes ausgeben.
      if (typeof data.startedAt === "number" && data.startedAt !== run.startedAt) {
        setRun(null);
        setStatus(null);
        if (typeof window !== "undefined") window.sessionStorage.removeItem(RUN_STORAGE_KEY);
        push("agent", "Ein anderer Lauf hat diesen Client übernommen. Fang oben neu an, wenn du wieder dran bist.");
        return;
      }

      setStatus(data);
      for (const line of data.lines ?? []) {
        if (line.i < lastLine.current) continue;
        lastLine.current = line.i + 1;
        const parsed = agentLogLine(line.text);
        if (parsed) push("agent", parsed.text, line.at, parsed.kind);
      }
      if (typeof data.next === "number" && data.next > lastLine.current) lastLine.current = data.next;

      const phase = clientPhase(data.connection);
      if (phase === "play" && !playSeen.current) {
        playSeen.current = true;
        push("agent", `Bin auf ${data.server} — als ${data.account}.`);
      }
    };

    void tick();
    const timer = setInterval(() => void tick(), 1500);
    return () => {
      cancelled = true;
      clearInterval(timer);
    };
  }, [push, run, sendTask]);

  useEffect(() => {
    messagesRef.current?.scrollTo({ top: messagesRef.current.scrollHeight, behavior: "smooth" });
  }, [messages, status]);

  /* ---------------------------------------------------------------- Aktionen */

  async function start() {
    setError(null);
    if (!account) {
      setError("Bitte zuerst mit Microsoft anmelden — der Agent spielt als echter Minecraft-Spieler.");
      return;
    }
    const parsed = parseEntryAddress(address);
    if (!parsed.ok) {
      setError(
        parsed.error === "invalid_port"
          ? "Der Port muss eine Zahl zwischen 1 und 65535 sein."
          : "Die Adresse sieht nicht richtig aus. Beispiel: mc.example.com",
      );
      return;
    }
    const clean = cleanTask(task);
    setBusy("starte Client …");
    const response = await fetch("/api/agent/start", {
      method: "POST",
      headers: { "content-type": "application/json", ...authHeader() },
      body: JSON.stringify({ server: parsed.value.address, task: clean }),
    });
    const data = (await response.json().catch(() => ({}))) as {
      ok?: boolean;
      error?: string;
      detail?: string;
      run?: { server: string; account: string; startedAt?: number };
    };
    setBusy(null);
    if (response.status === 401) {
      setNeedToken(true);
      setError("Zugangscode fehlt oder ist falsch.");
      return;
    }
    if (!data.ok) {
      setError(plainError(data.error, data.detail));
      return;
    }
    lastLine.current = 0;
    playSeen.current = false;
    setStatus(null);
    setMessages([]);
    setIdleRun(null);
    const startedAt = data.run?.startedAt ?? Date.now();
    if (typeof window !== "undefined") window.sessionStorage.setItem(RUN_STORAGE_KEY, String(startedAt));
    setRun({ server: data.run?.server ?? parsed.value.address, account: account.name, startedAt });
    setTask("");
    if (clean) push("user", clean);
    push(
      "agent",
      `Ich starte den Client für ${parsed.value.address} als ${account.name}. Das Verbinden dauert etwa 30 Sekunden — danach übernimmt der Agent.`,
    );
  }

  async function send() {
    const clean = cleanTask(task);
    if (!clean || busy) return;
    setError(null);
    if (!run) {
      await start();
      return;
    }
    push("user", clean);
    setTask("");
    setBusy("Aufgabe läuft…");
    const result = await sendTask(clean);
    setBusy(null);
    if (!result.ok) {
      setTask(clean);
      return;
    }
    if (result.queued) {
      setQueued((current) => [...current, clean]);
      push(
        "agent",
        `In der Warteschlange (Platz ${result.position ?? 1}). Ich nehme sie mir vor, sobald die letzte Aufgabe fertig ist.`,
      );
    }
  }

  async function stop(target: "task" | "client") {
    setBusy(target === "task" ? "stoppe…" : "beende Client…");
    const response = await fetch("/api/agent/stop", {
      method: "POST",
      headers: { "content-type": "application/json", ...authHeader() },
      body: JSON.stringify({ target }),
    });
    setBusy(null);
    if (response.status === 401) {
      setNeedToken(true);
      return;
    }
    if (target === "client") {
      setRun(null);
      setStatus(null);
      setMessages([]);
      setIdleRun(null);
      if (typeof window !== "undefined") window.sessionStorage.removeItem(RUN_STORAGE_KEY);
      setDrawer(false);
    } else {
      setQueued([]);
      push("agent", "Angehalten. Sag mir, was als Nächstes passieren soll.");
    }
  }

  async function applyToken() {
    const value = token.trim();
    if (!value) return;
    setBusy("prüfe Code …");
    const result = await loginWithToken(value);
    setBusy(null);
    if (!result.ok) {
      setError("Zugangscode falsch.");
      tokenRef.current?.focus();
      return;
    }
    setNeedToken(false);
    setError(null);
    await start();
  }

  const parsedAddress = parseEntryAddress(address);
  const hostBlocked =
    freeHosts.length > 0 && parsedAddress.ok && !freeHosts.includes(parsedAddress.value.host.toLowerCase());
  const phase: Phase = clientPhase(status?.connection);
  const chatting = run !== null;
  const live = status?.task?.active ? activityText(status.state?.detail) : null;
  const disconnectReason = status?.connection?.lastDisconnect?.reason ?? null;
  const statusText = busy ? busy : !chatting ? "bereit" : phase === "play" ? "online" : phase === "disconnected" ? "getrennt" : "verbinde…";
  const statusTone = busy ? "bg-accent" : !chatting ? "bg-[var(--status-idle)]" : phase === "play" ? "bg-ok" : "bg-warn";

  return (
    <div className="flex h-[100dvh] min-h-0 flex-col overflow-x-hidden bg-bg">
      <header className="flex h-14 flex-none items-center justify-between gap-3 border-b border-line bg-surface/95 px-4 sm:px-6">
        <div className="flex min-w-0 items-center gap-2.5">
          <span className="grid h-7 w-7 flex-none place-items-center rounded-[7px] bg-fg text-bg">
            <Boxes size={15} strokeWidth={2} />
          </span>
          <div className="min-w-0 leading-tight">
            <p className="text-[13px] font-semibold tracking-[-0.01em]">Blockmate</p>
            <p className="truncate text-[10.5px] text-muted">{chatting ? (run?.server ?? "") : "Minecraft-Agent"}</p>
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

      {!chatting ? (
        <main className="flex min-h-0 flex-1 justify-center overflow-y-auto px-4 py-8 sm:py-16">
          <div className="w-full max-w-[560px]">
            <h1 className="text-[24px] font-semibold tracking-[-0.02em] sm:text-[28px]">Dein Agent für deinen Server</h1>
            <p className="mt-2 text-[13px] leading-relaxed text-muted">
              Server-Adresse eintragen, sagen was er tun soll — Blockmate verbindet sich und legt los.
            </p>

            {idleRun ? (
              <div
                className="mt-4 flex flex-wrap items-center gap-x-3 gap-y-1 rounded-[8px] border border-line bg-surface-2 px-3 py-2 text-[12px] text-muted"
                data-testid="entry-idle-run"
              >
                <span className="min-w-0 flex-1">
                  Der Client läuft noch auf <span className="font-mono text-fg">{idleRun.server}</span>. Eine neue Aufgabe
                  startet ihn neu.
                </span>
                <button type="button" onClick={continueRun} className="text-accent underline-offset-2 hover:underline">
                  Weiter im Chat
                </button>
              </div>
            ) : null}

            <div className="mt-6 flex flex-col gap-4 rounded-[10px] border border-line bg-surface p-4 sm:p-5">
              <div className="rounded-[8px] border border-line bg-surface-2 p-3">
                {account ? (
                  <p className="text-[12px] text-fg">
                    Der Agent spielt als <span className="font-medium">{account.name}</span> — sein eigenes
                    Konto, nicht deins. Du musst dich nicht anmelden.
                  </p>
                ) : login ? (
                  <div className="flex flex-col gap-1.5">
                    <p className="text-[12px] text-fg">
                      Öffne{" "}
                      <a
                        className="text-accent underline-offset-2 hover:underline"
                        href={login.verificationUri}
                        target="_blank"
                        rel="noreferrer"
                      >
                        {login.verificationUri}
                      </a>{" "}
                      und gib den Code ein:
                    </p>
                    <p className="mono text-[18px] font-semibold tracking-[0.12em]">{login.userCode}</p>
                    <p className="text-[11px] text-muted">Ich warte, bis du bestätigt hast …</p>
                  </div>
                ) : (
                  <div className="flex flex-col gap-1.5">
                    <p className="text-[12px] text-muted">
                      Der Agent spielt als echter Minecraft-Spieler. Dafür einmal mit Microsoft anmelden.
                    </p>
                    <div className="flex flex-wrap items-center gap-2">
                      <Button variant="secondary" size="sm" onClick={() => void startLogin()} className="w-fit">
                        Mit Microsoft anmelden
                      </Button>
                      <label className="cursor-pointer text-[11.5px] text-accent underline-offset-2 hover:underline">
                        oder aus Launcher importieren
                        <input
                          type="file"
                          accept=".json,application/json"
                          className="hidden"
                          onChange={(event) => {
                            const file = event.target.files?.[0];
                            if (file) void importLauncher(file);
                          }}
                        />
                      </label>
                    </div>
                    {loginError ? <p className="text-[11px] text-danger">{loginError}</p> : null}
                    <p className="text-[10.5px] leading-snug text-muted">
                      Import: PrismLauncher/MultiMC <span className="font-mono">accounts.json</span> oder offizieller
                      Launcher <span className="font-mono">launcher_accounts.json</span>.
                    </p>
                  </div>
                )}
              </div>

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
                  <button type="button" className="text-accent underline-offset-2 hover:underline" onClick={() => setAddress("mc.kai.gg")}>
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
                    Dieser Server gehört nicht zu den freigeschalteten. Trag die Adresse deines eigenen Servers ein.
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
                      void send();
                    }
                  }}
                  rows={3}
                  placeholder="z. B. „fäll 10 Bäume und bring das Holz in die Kiste am Spawn“"
                  className="w-full resize-none rounded-[8px] border border-line bg-surface px-2.5 py-2 text-[13px] leading-relaxed text-fg outline-none transition-colors placeholder:text-placeholder hover:border-line-strong focus:border-accent focus:ring-2 focus:ring-accent-soft"
                  data-testid="entry-task"
                />
              </label>

              {needToken ? (
                <div className="flex flex-wrap items-center gap-2 rounded-[8px] bg-surface-2 px-2.5 py-2" data-testid="entry-token-row">
                  <span className="text-[11.5px] text-muted">Zugangscode</span>
                  <Input
                    ref={tokenRef}
                    type="password"
                    value={token}
                    onChange={(event) => setToken(event.target.value)}
                    onKeyDown={(event) => {
                      if (event.key === "Enter") {
                        event.preventDefault();
                        void applyToken();
                      }
                    }}
                    placeholder="aus ~/.secrets/aibrain-web.env"
                    className="h-8 w-full flex-1 sm:w-auto"
                    data-testid="entry-token"
                    autoComplete="off"
                  />
                  <Button variant="secondary" size="sm" onClick={() => void applyToken()} data-testid="entry-token-ok">
                    Weiter
                  </Button>
                </div>
              ) : null}

              {error ? (
                <p className="text-[12px] leading-snug text-danger" role="alert" data-testid="entry-error">
                  {error}
                </p>
              ) : null}

              <Button
                variant="primary"
                onClick={() => void send()}
                disabled={busy !== null || !address.trim()}
                className="h-10 w-full"
                data-testid="entry-submit"
              >
                {busy ? <Loader2 size={15} className="animate-spin" /> : <Play size={15} strokeWidth={1.8} />}
                {busy ?? "Agent starten"}
              </Button>

              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="text-[11.5px] text-muted">Ein Klick — danach reden wir im Chat.</span>
                {quotaText ? <span className="text-[11px] text-muted">{quotaText}</span> : null}
              </div>

              <Link
                href="/agents"
                className="flex items-center justify-center gap-1.5 text-[12px] text-accent underline-offset-2 hover:underline"
                data-testid="entry-agents-link"
              >
                Alle verfügbaren Agenten ansehen
              </Link>
            </div>

            <p className="mt-4 text-[11.5px] leading-snug text-muted">
              Du brauchst nichts zu installieren und dein Server bleibt unverändert: Der Agent tritt als echter
              Minecraft-Spieler bei. Einmal mit Microsoft anmelden, Adresse eintragen, fertig.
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

          {phase === "disconnected" ? (
            <div className="flex-none border-t border-line bg-surface px-4 py-2" data-testid="entry-disconnect">
              <div className="mx-auto w-full max-w-[760px] text-[11.5px] leading-snug text-warn">
                {plainDisconnect(disconnectReason)}
              </div>
            </div>
          ) : null}

          {needToken ? (
            <div className="flex-none border-t border-line bg-surface px-4 py-2" data-testid="entry-token-row">
              <div className="mx-auto flex w-full max-w-[760px] flex-wrap items-center gap-2">
                <span className="text-[11.5px] text-muted">Zugangscode</span>
                <Input
                  ref={tokenRef}
                  type="password"
                  value={token}
                  onChange={(event) => setToken(event.target.value)}
                  className="h-8 w-full flex-1 sm:w-auto"
                  placeholder="aus ~/.secrets/aibrain-web.env"
                  autoComplete="off"
                  data-testid="entry-token"
                />
                <Button variant="secondary" size="sm" onClick={() => void applyToken()}>
                  Weiter
                </Button>
              </div>
            </div>
          ) : null}

          {live ? (
            <div className="flex-none border-t border-line bg-surface-2 px-4 py-1.5" data-testid="entry-live-task">
              <div className="mx-auto flex w-full max-w-[760px] items-center gap-2 text-[11.5px] text-muted">
                <span className="h-1.5 w-1.5 flex-none animate-pulse rounded-full bg-accent" />
                <span className="min-w-0 flex-1 truncate font-mono" title={live} data-testid="entry-live-text">
                  {live}
                </span>
                <span className="flex-none tabular-nums" data-testid="entry-live-time">
                  {status?.task?.startedAt ? elapsed(status.task.startedAt) : ""}
                </span>
                <Button variant="ghost" size="sm" className="flex-none" onClick={() => void stop("task")} disabled={busy !== null} data-testid="entry-stop">
                  Stopp
                </Button>
              </div>
            </div>
          ) : null}

          <div className="flex-none border-t border-line bg-surface px-3 pb-[max(0.75rem,env(safe-area-inset-bottom))] pt-3">
            {queued.length > 0 ? (
              <div className="mx-auto mb-2 flex w-full max-w-[760px] items-center gap-2 text-[11px] text-muted" data-testid="chat-queue">
                <span className="h-1.5 w-1.5 flex-none rounded-full bg-warn" />
                <span className="min-w-0 flex-1 truncate">
                  {queued.length === 1 ? "Nächste Aufgabe wartet" : `${queued.length} Aufgaben warten`}
                  {": "}
                  <span className="font-mono" title={queued[0]}>{queued[0]}</span>
                </span>
              </div>
            ) : null}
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
                placeholder={phase === "play" ? "Was soll er als Nächstes tun?" : "Sobald verbunden, geht es hier weiter …"}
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
          <aside className="relative flex h-full w-[360px] max-w-[92vw] flex-col overflow-y-auto border-l border-line bg-surface" data-testid="entry-drawer">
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
                <p className="eyebrow">Client</p>
                {run ? (
                  <dl className="grid grid-cols-[86px_minmax(0,1fr)] gap-x-2 gap-y-1.5 text-[12px]">
                    <dt className="text-muted">Server</dt>
                    <dd className="truncate font-mono">{run.server}</dd>
                    <dt className="text-muted">Account</dt>
                    <dd className="truncate">{run.account}</dd>
                    <dt className="text-muted">Status</dt>
                    <dd>{phase === "play" ? "im Spiel" : phase === "disconnected" ? "getrennt" : "verbinde …"}</dd>
                    <dt className="text-muted">Position</dt>
                    <dd className="font-mono">
                      {status?.state?.pos ? status.state.pos.map((value) => Math.round(value)).join(" / ") : "–"}
                    </dd>
                    <dt className="text-muted">Leben</dt>
                    <dd>{typeof status?.state?.health === "number" ? `${Math.round(status.state.health)}/20` : "–"}</dd>
                  </dl>
                ) : (
                  <p className="text-[12px] text-muted">Noch kein Client gestartet.</p>
                )}
                {disconnectReason && phase !== "play" ? (
                  <p className="text-[11px] leading-snug text-muted">Letzte Meldung: {disconnectReason.slice(0, 200)}</p>
                ) : null}
              </section>

              {needToken ? (
                <section className="flex flex-col gap-2">
                  <p className="eyebrow">Zugang</p>
                  <label className="flex flex-col gap-1">
                    <span className="text-[11px] text-muted">Zugangscode</span>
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
                  href="/preise"
                  className="inline-flex h-9 items-center justify-between gap-2 rounded-[8px] border border-line bg-surface px-3 text-[12.5px] text-fg transition-colors hover:bg-surface-2"
                >
                  Tarife ansehen
                  <ExternalLink size={13} className="text-muted" />
                </Link>
                {run ? (
                  <Button variant="danger" onClick={() => void stop("client")} className="h-9" data-testid="entry-stop-client">
                    Client beenden
                  </Button>
                ) : null}
              </section>

              <p className="text-[11px] leading-snug text-muted">
                Der Agent verbindet sich als normaler Spieler (Minecraft 26.3). Auf Online-Servern genügt ein gültiger
                Microsoft-Account — es muss nichts am Server geändert werden.
              </p>
            </div>
          </aside>
        </div>
      ) : null}
    </div>
  );
}
