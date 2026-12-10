import { connection } from "next/server";

import { guardRead } from "@/lib/guard";
import { liveHubFor } from "@/lib/live";
import { targetFor } from "@/lib/live-target";

/**
 * WEB-3 AC2: `text/event-stream` with the same snapshot the mod returns from
 * `aibrain live`. One poll per second in the process, no matter how many tabs
 * subscribe; the cookie/token guard is the same as every other read route
 * (`EventSource` cannot send headers, so WEB-5's cookie is what authenticates).
 */

const PING_MS = 15_000;

export async function GET(request: Request) {
  await connection();
  const denied = guardRead(request, "/api/live", "status");
  if (denied) return denied;

  // WEB-8 sessions point at the player's own server; the classic console has
  // no cookie and falls back to the env target (token auth, like /api/status).
  const resolved = targetFor(request);
  if (!resolved) {
    return Response.json(
      { ok: false, error: "rcon_not_configured" },
      { status: 503, headers: { "cache-control": "no-store" } },
    );
  }
  const hub = liveHubFor(resolved.target);
  const encoder = new TextEncoder();
  let unsubscribe: (() => void) | null = null;
  let ping: ReturnType<typeof setInterval> | null = null;
  let closed = false;

  const stream = new ReadableStream<Uint8Array>({
    start(controller) {
      const send = (event: string, data: unknown) => {
        if (closed) return;
        try {
          controller.enqueue(encoder.encode(`event: ${event}\ndata: ${JSON.stringify(data)}\n\n`));
        } catch {
          closed = true;
        }
      };
      controller.enqueue(encoder.encode(": connected\n\n"));
      unsubscribe = hub.subscribe((frame) => {
        if (frame.type === "snapshot") send("snapshot", frame.snapshot);
        else send("event", frame.event);
      });
      // Proxies drop an idle stream; a comment line keeps it open.
      ping = setInterval(() => {
        if (closed) return;
        try {
          controller.enqueue(encoder.encode(": ping\n\n"));
        } catch {
          closed = true;
        }
      }, PING_MS);
      console.log(`[live] open subscribers=${hub.stats().subscribers} rcon/min=${hub.stats().pollsPerMinute}`);
      const shutdown = () => {
        if (closed) return;
        closed = true;
        unsubscribe?.();
        if (ping) clearInterval(ping);
        console.log(`[live] close subscribers=${hub.stats().subscribers} rcon/min=${hub.stats().pollsPerMinute}`);
        try {
          controller.close();
        } catch {
          /* already closed */
        }
      };
      request.signal.addEventListener("abort", shutdown);
    },
    cancel() {
      closed = true;
      unsubscribe?.();
      if (ping) clearInterval(ping);
    },
  });

  return new Response(stream, {
    headers: {
      "content-type": "text/event-stream; charset=utf-8",
      "cache-control": "no-store, no-transform",
      connection: "keep-alive",
      // Traefik/nginx must not buffer the stream.
      "x-accel-buffering": "no",
    },
  });
}
