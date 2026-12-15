import { spawn } from "node:child_process";
import { connection } from "next/server";

import { repoRoot } from "@/lib/agent-run";
import { guardRead } from "@/lib/guard";

/**
 * Live-Bild des Agenten: liefert den Xvfb-Fensterinhalt des Minecraft-Clients
 * als MJPEG-Strom (`multipart/x-mixed-replace`, boundary `frame`). Die Aufnahme
 * macht `scripts/agent_stream.py` (xwd + Pillow, ~4 Bilder/s); hier wird der
 * Kindprozess nur an den Browser durchgereicht und beim Schließen beendet.
 */
export async function GET(request: Request) {
  const denied = guardRead(request, "/api/stream", "agent.stream");
  if (denied) return denied;
  await connection();

  const child = spawn("python3", [`${repoRoot()}/scripts/agent_stream.py`], {
    cwd: repoRoot(),
    env: {
      ...process.env,
      PATH: "/usr/local/bin:/usr/bin:/bin",
    },
    stdio: ["ignore", "pipe", "pipe"],
  });

  let closed = false;
  const stream = new ReadableStream<Uint8Array>({
    start(controller) {
      const close = () => {
        if (closed) return;
        closed = true;
        try {
          controller.close();
        } catch {
          /* schon geschlossen */
        }
      };
      child.stdout?.on("data", (chunk: Buffer) => {
        if (closed) return;
        try {
          controller.enqueue(new Uint8Array(chunk));
        } catch {
          close();
        }
      });
      child.stderr?.on("data", (chunk: Buffer) => {
        const text = chunk.toString("utf8").trim();
        if (text) console.warn(`[stream] ${text.slice(0, 200)}`);
      });
      child.on("error", (error) => {
        console.warn(`[stream] ${error.message}`);
        close();
      });
      child.on("exit", close);
      request.signal.addEventListener("abort", () => {
        child.kill("SIGTERM");
        close();
      });
    },
    cancel() {
      closed = true;
      child.kill("SIGTERM");
    },
  });

  return new Response(stream, {
    headers: {
      "content-type": "multipart/x-mixed-replace; boundary=frame",
      "cache-control": "no-store, no-cache, must-revalidate",
      "x-accel-buffering": "no",
    },
  });
}
