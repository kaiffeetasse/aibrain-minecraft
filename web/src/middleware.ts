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
const LEGACY_PATHS = new Set(["/dashboard", "/sessions", "/runs"]);

export function middleware(request: NextRequest) {
  const host = (request.headers.get("host") ?? "").toLowerCase();

  if (host === "play.kai.gg" || host.startsWith("play.kai.gg:")) {
    const target = request.nextUrl.clone();
    target.protocol = "https:";
    target.host = "aibrain.kai.gg";
    target.port = "";
    return NextResponse.redirect(target, 308);
  }

  if (LEGACY_PATHS.has(request.nextUrl.pathname)) {
    return NextResponse.redirect(new URL("/", request.url), 307);
  }

  return NextResponse.next();
}

export const config = {
  matcher: ["/((?!api|_next/static|_next/image|favicon.ico).*)"],
};
