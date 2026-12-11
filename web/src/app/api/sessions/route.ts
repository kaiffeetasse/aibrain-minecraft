import { connection } from "next/server";

import { guard, guardRead } from "@/lib/guard";
import { sharedSession, viewerCount } from "@/lib/shared-session";

/**
 * Ein Agent, eine Session (PO 11.12.).
 *
 * Die Liste hat genau ein Element — die Form bleibt, damit bestehende Aufrufer
 * nicht brechen. Eine zweite Session anzulegen ist kein Feature, sondern ein
 * Fehler am Produktmodell (409). Skalierung, Kontingente und Preise kommen
 * später; jetzt zählt, dass die eine Session funktioniert.
 */
export async function GET(request: Request) {
  const denied = guardRead(request, "/api/sessions", "sessions.read");
  if (denied) return denied;
  await connection();

  const session = sharedSession();
  return Response.json(
    {
      ok: true,
      single: true,
      viewers: viewerCount(),
      sessions: [
        {
          id: session.id,
          server: session.server,
          username: session.account,
          status: "online",
          errorCode: null,
          error: null,
          onlineAt: new Date(session.startedAt).toISOString(),
          createdAt: new Date(session.startedAt).toISOString(),
          state: { online: true, pos: null, health: null, food: null, detail: session.note ?? null },
        },
      ],
    },
    { headers: { "cache-control": "no-store" } },
  );
}

export async function POST(request: Request) {
  const denied = guard(request, "sessions-create", { route: "/api/sessions", action: "sessions.create", audit: true });
  if (denied) return denied;
  return Response.json(
    {
      ok: false,
      error: "single_session",
      detail: "Blockmate läuft mit genau einem Agenten und einer Session. Steuere sie über die Startseite.",
    },
    { status: 409, headers: { "cache-control": "no-store" } },
  );
}
