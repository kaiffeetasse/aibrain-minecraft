"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { Bot, MapPin, OctagonX, Play, RefreshCw } from "lucide-react";

import { Card, CardBody, CardHead } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Field, Input } from "@/components/ui/input";
import { describeError } from "@/lib/error-text";

type SessionView = {
  id: string;
  server: string;
  username: string;
  port: number;
  status: "starting" | "connecting" | "online" | "disconnected" | "failed" | "stopping" | "stopped";
  errorCode: string | null;
  error: string | null;
  onlineAt: string | null;
  createdAt: string;
  state: { online: boolean; pos: [number, number, number] | null; health: number | null; food: number | null; detail: string | null };
};

const STATUS: Record<SessionView["status"], { text: string; tone: "neutral" | "accent" | "ok" | "warn" | "danger" }> = {
  starting: { text: "startet", tone: "neutral" },
  connecting: { text: "verbindet", tone: "accent" },
  online: { text: "online", tone: "ok" },
  disconnected: { text: "getrennt", tone: "warn" },
  failed: { text: "fehlgeschlagen", tone: "danger" },
  stopping: { text: "wird beendet", tone: "neutral" },
  stopped: { text: "beendet", tone: "neutral" },
};

export default function SessionsPage() {
  const [token, setToken] = useState("");
  const [server, setServer] = useState("");
  const [username, setUsername] = useState("");
  const [consent, setConsent] = useState(false);
  const [sessions, setSessions] = useState<SessionView[]>([]);
  const [busy, setBusy] = useState<string | null>(null);
  const [message, setMessage] = useState<{ kind: "ok" | "fail"; text: string } | null>(null);
  const [target, setTarget] = useState<Record<string, { x: string; y: string; z: string }>>({});
  const timer = useRef<ReturnType<typeof setInterval> | null>(null);

  const headers = useCallback(
    (json = false) => {
      // The first render still has an empty `token`; use the stored code so the
      // initial poll does not answer 401 before the state effect runs.
      const current = token || (typeof window === "undefined" ? "" : sessionStorage.getItem("aibrain_token") || "");
      return {
        ...(json ? { "content-type": "application/json" } : {}),
        ...(current ? { "x-aibrain-token": current } : {}),
      };
    },
    [token],
  );

  const load = useCallback(async () => {
    const response = await fetch("/api/sessions", { headers: headers(), cache: "no-store" });
    const answer = (await response.json().catch(() => ({ ok: false }))) as {
      ok: boolean;
      sessions?: SessionView[];
      error?: string;
      detail?: string;
    };
    if (answer.ok && answer.sessions) {
      setSessions(answer.sessions);
    } else if (response.status === 503) {
      setMessage({ kind: "fail", text: describeError(answer.error, answer.detail) });
    }
  }, [headers]);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setToken(sessionStorage.getItem("aibrain_token") ?? "");
  }, []);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void load();
    if (timer.current) clearInterval(timer.current);
    timer.current = setInterval(() => {
      if (document.visibilityState === "visible") void load();
    }, 2000);
    return () => {
      if (timer.current) clearInterval(timer.current);
    };
  }, [load]);

  const start = useCallback(async () => {
    setBusy("start");
    setMessage(null);
    if (token.trim()) sessionStorage.setItem("aibrain_token", token);
    const response = await fetch("/api/sessions", {
      method: "POST",
      headers: headers(true),
      body: JSON.stringify({ server, username, consent }),
    });
    const answer = (await response.json().catch(() => ({ ok: false, error: `HTTP ${response.status}` }))) as {
      ok: boolean;
      session?: SessionView;
      error?: string;
      detail?: string;
    };
    setBusy(null);
    if (answer.ok && answer.session) {
      setSessions((current) => [answer.session as SessionView, ...current.filter((entry) => entry.id !== answer.session?.id)]);
      setMessage({ kind: "ok", text: `${answer.session.username} startet auf ${answer.session.server}.` });
      setConsent(false);
    } else {
      setMessage({ kind: "fail", text: describeError(answer.error, answer.detail) });
    }
    void load();
  }, [consent, headers, load, server, token, username]);

  const stop = useCallback(
    async (session: SessionView) => {
      setBusy(session.id);
      const response = await fetch(`/api/sessions/${session.id}`, { method: "DELETE", headers: headers() });
      const answer = (await response.json().catch(() => ({ ok: false }))) as { ok: boolean; error?: string; detail?: string };
      setBusy(null);
      setMessage(answer.ok ? { kind: "ok", text: `${session.username} wird beendet.` } : { kind: "fail", text: describeError(answer.error, answer.detail) });
      void load();
    },
    [headers, load],
  );

  const send = useCallback(
    async (session: SessionView, action: "goto" | "stop") => {
      setBusy(`${session.id}:${action}`);
      const coords = target[session.id] ?? { x: "", y: "", z: "" };
      const response = await fetch(`/api/sessions/${session.id}/task`, {
        method: "POST",
        headers: headers(true),
        body: JSON.stringify(
          action === "stop" ? { action } : { action, x: Number(coords.x), y: Number(coords.y), z: Number(coords.z) },
        ),
      });
      const answer = (await response.json().catch(() => ({ ok: false }))) as { ok: boolean; error?: string; detail?: string };
      setBusy(null);
      setMessage(
        answer.ok
          ? { kind: "ok", text: action === "stop" ? `Auftrag von ${session.username} gestoppt.` : `${session.username} läuft zum Ziel.` }
          : { kind: "fail", text: describeError(answer.error, answer.detail) },
      );
    },
    [headers, target],
  );

  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="eyebrow">Sessions</p>
          <h2 className="mt-1 text-[19px] font-semibold tracking-[-0.01em]">Server eingeben, Bot joint</h2>
          <p className="mt-1 max-w-2xl text-[12.5px] text-muted">
            Der Bot läuft als echter 26.3-Client auf deinem Server — ohne Mod. Nur Server mit{" "}
            <span className="font-mono">online-mode=false</span>; der Name muss auf der Whitelist stehen.
          </p>
        </div>
        <Badge tone={sessions.some((entry) => entry.status === "online") ? "ok" : "neutral"} dot>
          {sessions.filter((entry) => entry.status === "online").length} online
        </Badge>
      </div>

      {message ? (
        <p className={`text-[12px] ${message.kind === "ok" ? "text-ok" : "text-danger"}`} role="status">
          {message.text}
        </p>
      ) : null}

      <div className="grid gap-4 lg:grid-cols-[minmax(0,360px)_minmax(0,1fr)]">
        <Card>
          <CardHead title="Neue Session" hint="Start dauert 20–40 s" />
          <CardBody className="flex flex-col gap-3">
            <Field label="Control-Token" hint="AIBRAIN_WEB_TOKEN; bleibt nur in diesem Tab">
              <Input
                type="password"
                value={token}
                onChange={(event) => {
                  setToken(event.target.value);
                  sessionStorage.setItem("aibrain_token", event.target.value);
                }}
                placeholder="Token"
                autoComplete="off"
              />
            </Field>
            <Field label="Server" hint="host:port — ohne Port gilt 25565">
              <Input value={server} onChange={(event) => setServer(event.target.value)} placeholder="play.example.org:25565" />
            </Field>
            <Field label="Bot-Name" hint="3–16 Zeichen, Groß-/Kleinschreibung wie in der Whitelist">
              <Input value={username} onChange={(event) => setUsername(event.target.value)} placeholder="Blockmate" />
            </Field>
            <label className="flex items-start gap-2 text-[11.5px] leading-snug text-muted">
              <input
                type="checkbox"
                checked={consent}
                onChange={(event) => setConsent(event.target.checked)}
                className="mt-0.5 h-3.5 w-3.5 accent-[var(--check-accent)]"
              />
              <span>Ich betreibe diesen Server oder habe die Erlaubnis des Betreibers, hier einen Bot einzusetzen.</span>
            </label>
            <Button variant="primary" onClick={() => void start()} disabled={busy !== null || !server || !username || !consent}>
              <Play size={14} strokeWidth={1.8} /> Starten
            </Button>
          </CardBody>
        </Card>

        <div className="flex flex-col gap-3">
          {sessions.length === 0 ? (
            <Card>
              <CardBody>
                <p className="text-[12px] text-muted">Noch keine Session. Server eintragen und starten.</p>
              </CardBody>
            </Card>
          ) : null}
          {sessions.map((session) => {
            const status = STATUS[session.status];
            const coords = target[session.id] ?? { x: "", y: "", z: "" };
            return (
              <Card key={session.id}>
                <CardHead
                  title={session.username}
                  hint={session.server}
                  action={
                    <Badge tone={status.tone} dot>
                      <span data-testid="session-status">{status.text}</span>
                    </Badge>
                  }
                />
                <CardBody className="flex flex-col gap-3">
                  <div className="flex flex-wrap items-center gap-x-4 gap-y-1 font-mono text-[11px] text-muted">
                    {session.state.pos ? (
                      <span className="inline-flex items-center gap-1">
                        <MapPin size={12} strokeWidth={1.6} />
                        {session.state.pos.map((value) => Math.round(value)).join(" / ")}
                      </span>
                    ) : (
                      <span>{session.state.detail ?? "wartet auf Welt"}</span>
                    )}
                    <span>HP {session.state.health ?? "–"}</span>
                    <span>Hunger {session.state.food ?? "–"}</span>
                  </div>
                  {session.errorCode ? (
                    <p className="text-[11.5px] text-danger">{session.error ?? describeError(session.errorCode, undefined)}</p>
                  ) : null}
                  <div className="flex flex-wrap items-end gap-2">
                    <Input
                      className="h-8 w-[68px] font-mono"
                      value={coords.x}
                      onChange={(event) => setTarget((all) => ({ ...all, [session.id]: { ...coords, x: event.target.value } }))}
                      placeholder="x"
                      disabled={session.status !== "online"}
                    />
                    <Input
                      className="h-8 w-[68px] font-mono"
                      value={coords.y}
                      onChange={(event) => setTarget((all) => ({ ...all, [session.id]: { ...coords, y: event.target.value } }))}
                      placeholder="y"
                      disabled={session.status !== "online"}
                    />
                    <Input
                      className="h-8 w-[68px] font-mono"
                      value={coords.z}
                      onChange={(event) => setTarget((all) => ({ ...all, [session.id]: { ...coords, z: event.target.value } }))}
                      placeholder="z"
                      disabled={session.status !== "online"}
                    />
                    <Button
                      variant="secondary"
                      onClick={() => void send(session, "goto")}
                      disabled={session.status !== "online" || busy !== null || !coords.x || !coords.y || !coords.z}
                    >
                      <Bot size={14} strokeWidth={1.8} /> Gehe zu
                    </Button>
                    <Button
                      variant="ghost"
                      onClick={() => void send(session, "stop")}
                      disabled={session.status !== "online" || busy !== null}
                    >
                      <RefreshCw size={14} strokeWidth={1.8} /> Auftrag stoppen
                    </Button>
                    <Button
                      variant="ghost"
                      onClick={() => void stop(session)}
                      disabled={busy !== null || session.status === "stopped" || session.status === "failed"}
                    >
                      <OctagonX size={14} strokeWidth={1.8} /> Beenden
                    </Button>
                  </div>
                </CardBody>
              </Card>
            );
          })}
        </div>
      </div>
    </div>
  );
}
