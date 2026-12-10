"use client";

import { useEffect, useRef, useState } from "react";

import type { LiveEvent, LiveSnapshot } from "@/lib/live-hub";

/**
 * WEB-3 3c: the dashboard hangs on the SSE hub (`/api/live`) instead of polling.
 *
 * One stream per tab, but the server polls RCON once for all of them — the tab
 * count no longer multiplies server connections (AC6). If the stream fails
 * three times (a server without a session cookie, a proxy that buffers), the
 * hook falls back to the old `GET /api/status` every 3 s and says so, instead
 * of leaving the tiles silently frozen.
 */
export type LiveMode = "connecting" | "live" | "polling" | "offline";

export type LiveState = {
  snapshot: LiveSnapshot | null;
  events: LiveEvent[];
  mode: LiveMode;
  /** Try the stream again — e.g. right after the access code was accepted. */
  retry: () => void;
};

const MAX_EVENTS = 30;
const MAX_TRAIL = 600;

const OFFLINE: LiveSnapshot = {
  v: 1,
  ts: 0,
  online: false,
  agent: { state: "unknown", detail: "", lastResult: "", task: null },
  bot: null,
  queue: [],
  eventSeq: 0,
  trail: [],
};

function appendPoint(trail: Array<[number, number, number]>, pos: [number, number, number]) {
  const last = trail[trail.length - 1];
  const moved = !last || Math.abs(last[0] - pos[0]) >= 0.5 || Math.abs(last[2] - pos[2]) >= 0.5;
  const next = moved ? [...trail, pos] : trail;
  return next.length > MAX_TRAIL ? next.slice(next.length - MAX_TRAIL) : next;
}

export function useLive(token: string): LiveState {
  const [snapshot, setSnapshot] = useState<LiveSnapshot | null>(null);
  const [events, setEvents] = useState<LiveEvent[]>([]);
  const [mode, setMode] = useState<LiveMode>("connecting");
  const [attempt, setAttempt] = useState(0);
  const failsRef = useRef(0);
  const trailRef = useRef<Array<[number, number, number]>>([]);

  useEffect(() => {
    let closed = false;
    let source: EventSource | null = null;
    let poller: ReturnType<typeof setInterval> | null = null;
    let gotFrame = false;
    // A new token is a new attempt: do not keep an old "offline" on screen.
    const reset = setTimeout(() => setMode("connecting"), 0);

    const pushSnapshot = (next: LiveSnapshot) => {
      if (closed) return;
      if (next.trail?.length) trailRef.current = next.trail;
      else if (next.bot) trailRef.current = appendPoint(trailRef.current, next.bot.pos);
      setSnapshot({ ...next, trail: trailRef.current });
    };

    const startPolling = () => {
      if (poller || closed) return;
      source?.close();
      source = null;
      setMode("polling");
      const ask = async () => {
        try {
          // Same document as the stream (`aibrain live`): inventory, queue and
          // the trail do not get poorer just because SSE is unavailable.
          const response = await fetch("/api/snapshot", {
            cache: "no-store",
            headers: token ? { "x-aibrain-token": token } : {},
          });
          const data = (await response.json()) as { ok?: boolean; snapshot?: LiveSnapshot; error?: string };
          if (closed) return;
          if (!response.ok || !data.ok || !data.snapshot) {
            setMode("offline");
            setSnapshot({ ...OFFLINE, ts: Date.now(), error: data.error ?? `HTTP ${response.status}` });
            return;
          }
          setMode("polling");
          pushSnapshot({ ...data.snapshot, online: true });
        } catch (error) {
          if (closed) return;
          setMode("offline");
          setSnapshot({ ...OFFLINE, ts: Date.now(), error: error instanceof Error ? error.message : String(error) });
        }
      };
      void ask();
      poller = setInterval(() => void ask(), 3000);
    };

    if (typeof EventSource === "undefined") {
      startPolling();
      return () => {
        closed = true;
        if (poller) clearInterval(poller);
      };
    }

    // Chrome does not retry an EventSource that answered 401/502 — it fires one
    // error and stays closed. So the fallback cannot wait for three errors: if
    // no snapshot arrives shortly (no cookie login yet, proxy buffers the
    // stream), poll `/api/status` and say so.
    const watchdog = setTimeout(() => {
      if (!gotFrame && !closed) startPolling();
    }, 4000);

    source = new EventSource("/api/live");
    source.addEventListener("snapshot", (message) => {
      failsRef.current = 0;
      gotFrame = true;
      clearTimeout(watchdog);
      if (poller) {
        clearInterval(poller);
        poller = null;
      }
      setMode("live");
      try {
        pushSnapshot(JSON.parse((message as MessageEvent<string>).data) as LiveSnapshot);
      } catch {
        /* a broken frame is not worth a toast; the next one follows in a second */
      }
    });
    source.addEventListener("event", (message) => {
      try {
        const event = JSON.parse((message as MessageEvent<string>).data) as LiveEvent;
        if (typeof event?.seq !== "number") return;
        setEvents((previous) => (previous.some((item) => item.seq === event.seq) ? previous : [...previous, event].slice(-MAX_EVENTS)));
      } catch {
        /* ignore */
      }
    });
    source.onerror = () => {
      if (closed) return;
      failsRef.current += 1;
      if (failsRef.current >= 3) {
        source?.close();
        source = null;
        startPolling();
      }
    };

    return () => {
      closed = true;
      clearTimeout(reset);
      clearTimeout(watchdog);
      source?.close();
      if (poller) clearInterval(poller);
    };
  }, [token, attempt]);

  return { snapshot, events, mode, retry: () => setAttempt((value) => value + 1) };
}
