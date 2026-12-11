import { NextResponse, type NextRequest } from "next/server";

/**
 * Eine Produktoberfläche, eine Adresse (PO-Entscheidung 2026-12-10).
 *
 * Vorher gab es dieselbe App unter zwei Hostnamen und vier fast gleiche Seiten.
 * Jetzt gilt:
 *  - play.kai.gg  -> 308 auf aibrain.kai.gg (eine Domain, ein Einstieg)
 *  - /dashboard, /sessions, /runs -> 307 auf / (die Startseite zeigt das alles
 *    bereits: Live-Aktivität, Verlauf, Session)
 *  - /connect bleibt als "Erweitert" erreichbar (Rollen, Guard, Quota), steht
 *    aber nicht mehr in der Hauptnavigation.
 */
const LEGACY_PATHS = new Set(["/dashboard", "/sessions", "/runs", "/connect"]);

/**
 * Preise, Rollen und Kontingente sind zurückgestellt (PO 11.12.: erst die
 * Funktionen). Die Seiten bleiben im Code, sind aber nicht mehr erreichbar —
 * niemand soll ein Produktversprechen sehen, das noch nicht gebaut ist.
 */
const PARKED_PATHS = new Set(["/preise"]);
/** Alter Name der Konsole. */
const ALIASES: Record<string, string> = { "/konsole": "/connect" };

export function middleware(request: NextRequest) {
  const host = (request.headers.get("host") ?? "").toLowerCase();

  if (host === "play.kai.gg" || host.startsWith("play.kai.gg:")) {
    const target = request.nextUrl.clone();
    target.protocol = "https:";
    target.host = "aibrain.kai.gg";
    target.port = "";
    return NextResponse.redirect(target, 308);
  }

  if (PARKED_PATHS.has(request.nextUrl.pathname)) {
    return NextResponse.redirect(new URL("/", request.url), 307);
  }

  if (LEGACY_PATHS.has(request.nextUrl.pathname)) {
    return NextResponse.redirect(new URL("/", request.url), 307);
  }
  const alias = ALIASES[request.nextUrl.pathname];
  if (alias) {
    return NextResponse.redirect(new URL(alias, request.url), 307);
  }

  return NextResponse.next();
}

export const config = {
  matcher: ["/((?!api|_next/static|_next/image|favicon.ico).*)"],
};
