# WEB-5 · Web-Sicherheit: Token-Pflicht, Rate-Limits, Audit-Log

| Feld | Wert |
|---|---|
| **Epic** | WEB – Web-Konsole und Steuerung |
| **Priorität** | P1 (TODO führt es unter P2; vor dem Produktivbetrieb von WEB-2 ist es Pflicht, weil Sessions RAM und fremde Server betreffen) |
| **Horizont** | H1 |
| **Aufwand** | M (1–2 Tage) |
| **Abhängig von** | – (Grundlage für WEB-2, WEB-3, WEB-6). OPS-4 (`doctor.py` prüft `AIBRAIN_WEB_TOKEN`, `AIBRAIN_SESSION_SECRET`), OPS-2 (CI baut `web/` mit Dummy-Env); Volume für `web/data` und Traefik-Middleware auf dem VPS (keine OPS-Story) |
| **Quelle** | TODO P2 „Betrieb und Qualität → Sicherheit: Token-Pflicht für alle Web-Endpunkte, Rate-Limits, Audit-Log"; HANDOVER §5 (Produktion `aibrain.kai.gg`, Web-Admin-Token) |
| **Status** | in Arbeit — Token-Pflicht, fail-closed und SSRF-Gate live seit 2026-12-08 (s. WEB-2). **2026-12-09 Sitzung pro Browser**: `/api/session` hält den RCON-Zugang in einer Map je `bm_sid`-Cookie (httpOnly, `SameSite=Lax`, `Secure` hinter TLS, TTL 2 h, max. 32 gleichzeitige Sitzungen, abgelaufene werden beim Zugriff verworfen); Rollenwechsel und die offene Ledger-Zeile (`pending`) hängen an derselben ID, `DELETE` räumt nur die eigene Sitzung auf. **2026-12-09 06:15 Rate-Limits + Audit + Header**: `web/src/lib/ratelimit.ts` (Sliding-Window je `<IP>|<Klasse>`, injizierbare Uhr, Aufräumen nach 5 min), `web/src/lib/guard.ts` (`guard`/`guardRead`/`throttle` — 429 **vor** 401, Audit nur beim ersten Block je Fenster), alle 13 Routen umgestellt; `audit.ts` kürzt IPs (`/24` bzw. `/48`) und redigiert Token/RCON-Passwort/32+-Hex; jede steuernde Aktion schreibt eine Zeile (`session.create|role|guard|remove|task|skill|logout`, `command`, `sessions.create`), `/api/health`+`/api/defaults` sind öffentlich, aber limitiert; CSP/nosniff/Referrer/Permissions/X-Frame in `next.config.ts`. Offen: Cookie-Login (AC3), `viewer`-Rolle (AC6), CSRF-Origin-Prüfung (AC4), Sitzungs-Owner an ein Konto binden (WEB-1). Belege s. ACs; Screenshots `docs/web/web5-{start,password,chat,drawer}-{1440,390}.png`. **2026-12-09 07:50 Cookie-Login, CSRF-Origin, viewer** (AC3/AC4/AC6/AC9): `POST /api/session {"action":"login"}` → 204 + signiertes HttpOnly-Cookie (`SameSite=Strict`, 12 h, `Secure` bei TLS), `logout` löscht es; `guard` prüft bei Cookie-Writes den Origin (403 `bad_origin`) und Rollen (viewer: Status ohne `rcon.host`, Steuern 403); der Browser speichert **kein** Token mehr (alle `sessionStorage`-Zugriffe entfernt), Reload bleibt angemeldet. Belege: 105 Vitest (15 Dateien), Smoke 8/8, Playwright 1440/390 mit Cookie ohne 4xx/5xx, Screenshots `docs/web/web5-cookie-{start,drawer}-{1440,390}.png`. |

## User Story
Als Betreiber der öffentlich erreichbaren Konsole `https://aibrain.kai.gg` möchte ich, dass jeder Endpunkt
eine Anmeldung verlangt, Missbrauch gebremst wird und jede steuernde Aktion nachvollziehbar protokolliert
ist, damit niemand Fremdes den Bot steuert, den Server ausspäht oder Kosten verursacht.

## Ausgangslage (Ist-Zustand)
Befunde aus dem Code (Stand `main`, `web/`):
1. **Fail-open:** `web/src/app/api/command/route.ts` prüft `x-aibrain-token` nur, wenn
   `AIBRAIN_WEB_TOKEN` gesetzt ist. Fehlt die Variable (z. B. vergessen in `.env`), darf jeder alle
   Befehle aus `ALLOWED` (`web/src/lib/agent.ts`) ausführen, darunter `aibrain task …`,
   `aibrain remove`, `time set`, `gamerule`, `difficulty`.
2. **Öffentlicher Status:** `GET /api/status` hat gar keine Prüfung und gibt `rcon.host`, `rcon.port`,
   `agentDetail` und `lastResult` (Aufgabentexte) heraus.
3. **Vergleich nicht zeitkonstant:** `provided !== expected`.
4. **Token im `localStorage`:** `dashboard/page.tsx` speichert das Token unter `aibrain_token`. Jedes
   eingeschleuste Skript (XSS) kann es lesen.
5. **Keine Rate-Limits** und **kein Audit-Log**. Der Verlauf liegt nur im Browser (`aibrain_history`).
6. Keine Sicherheits-Header (`next.config.ts` hat kein `headers()`).
7. Positiv: Allowlist für RCON-Befehle (`isAllowedCommand`), RCON-Port im Compose nur an `127.0.0.1`.

## Ziel (Soll-Zustand)
- Jeder `/api/*`-Endpunkt außer `GET /api/health` verlangt eine Anmeldung. Ohne konfiguriertes Token
  verweigert die Konsole in Produktion den Dienst (fail-closed).
- Zwei Rollen: `operator` (steuern) und `viewer` (nur lesen, z. B. für Freunde).
- Browser melden sich einmal an und erhalten ein HttpOnly-Cookie. Kein Token im `localStorage`.
- Rate-Limits pro IP und Endpunktklasse, mit Sperre nach wiederholten Fehlversuchen.
- Ein Audit-Log im JSONL-Format hält jede steuernde Aktion und jede Ablehnung fest, ohne Geheimnisse
  und mit gekürzter IP.

## Umsetzung
1. `web/src/lib/auth.ts` (neu):
   ```ts
   export type Role = "viewer" | "operator";
   export type Principal = { role: Role; via: "bearer" | "legacy-header" | "cookie" };
   export function authConfig(): { configured: boolean; insecureDev: boolean };
   export function checkToken(provided: string): Role | null;        // timingSafeEqual auf SHA-256-Digests
   export function issueSession(role: Role, ttlSeconds?: number): string;   // "v1.<role>.<exp>.<hmac>"
   export function verifySession(value: string): Role | null;
   export function principalFrom(request: Request): Principal | null;
   ```
   - Env: `AIBRAIN_WEB_TOKEN` (operator), `AIBRAIN_WEB_VIEW_TOKEN` (viewer, optional),
     `AIBRAIN_SESSION_SECRET` (≥ 32 Byte, Pflicht für Cookies), `AIBRAIN_WEB_ORIGIN`
     (z. B. `https://aibrain.kai.gg`), `AIBRAIN_WEB_INSECURE_DEV=1` (nur Dev, nie in Produktion).
   - Token-Quellen in dieser Reihenfolge: `Authorization: Bearer …`, `x-aibrain-token` (Altlast, mit
     Header `Deprecation: true` beantworten), Cookie `aibrain_session`.
   - Vergleich: `crypto.timingSafeEqual(sha256(provided), sha256(expected))`.
   - Cookie: HMAC-SHA256 über `v1.<role>.<exp>` mit `AIBRAIN_SESSION_SECRET`, Laufzeit 12 h.
2. `web/src/lib/guard.ts` (neu): ein Wrapper statt globaler Middleware (explizit, testbar):
   ```ts
   export function guarded(
     handler: (request: Request, ctx: { principal: Principal; reqId: string }, routeCtx: unknown) => Promise<Response>,
     opts: { role: Role; limit: LimitClass; audit?: string },
   ): (request: Request, routeCtx: unknown) => Promise<Response>;
   ```
   Ablauf: Request-ID → Rate-Limit → Auth (401/403) → Origin-Prüfung (Schritt 5) → Handler →
   Audit-Eintrag. Fehlt in `NODE_ENV=production` das Token → 503 `{"ok":false,"error":"auth_not_configured"}`.
   Alle bestehenden und neuen Route Handler nutzen `guarded`:

| Route | Rolle | Limitklasse | Audit |
|---|---|---|---|
| `GET /api/health` (neu) | – | `read` | nein |
| `POST /api/session` (neu) / `DELETE /api/session` | – / beliebig | `auth` | ja (`login`, `logout`) |
| `GET /api/status` | viewer | `read` | nein |
| `POST /api/command` | operator | `command` | ja |
| `GET /api/live` (WEB-3) | viewer | `read` (nur Verbindungsaufbau) | nein |
| `GET/POST /api/queue`, `DELETE /api/queue/[id]` (WEB-3) | viewer / operator | `read` / `task` | POST/DELETE ja |
| `GET /api/history`, `GET /api/usage` (WEB-3/6) | viewer | `read` | nein |
| `GET/POST /api/sessions`, `DELETE /api/sessions/[id]`, `POST …/task` (WEB-2) | viewer / operator | `read` / `sessions-create` / `task` | POST/DELETE ja |
| `GET /api/audit` (neu) | operator | `read` | nein |

3. `web/src/lib/ratelimit.ts` (neu): Token-Bucket im Speicher, Schlüssel `<ip>|<klasse>`, Aufräumen alle
   5 min.

| Klasse | Grenze | Zusatz |
|---|---|---|
| `auth` | 5 / min / IP | Nach 10 Fehlschlägen in 15 min: Sperre 15 min für diese IP (auch bei richtigem Token) |
| `command` | 30 / min / IP | – |
| `task` | 6 / min / IP | – |
| `sessions-create` | 3 / h / IP | schützt RAM (WEB-1) und fremde Server |
| `read` | 120 / min / IP | – |

   Antwort bei Überschreitung: `429 {"ok":false,"error":"rate_limited","retryAfter":12}` mit Header
   `Retry-After`. Client-IP: Ist `AIBRAIN_TRUST_PROXY=1` (Produktion hinter Traefik), gilt der **erste**
   Eintrag aus `x-forwarded-for`. (?) Traefik hängt standardmäßig an; den richtigen Index mit einer
   echten Anfrage prüfen. Sonst gilt die Verbindungsadresse; in Route Handlern ist sie nicht direkt
   verfügbar, daher in Dev `"local"`.
4. `web/src/lib/audit.ts` (neu): `audit(entry: AuditEntry): Promise<void>`, hängt an
   `AIBRAIN_AUDIT_FILE` (Default `${AIBRAIN_DATA_DIR:-./data}/audit.jsonl`) an. Rotation bei 10 MB nach
   `audit.jsonl.1 … .5`. Schreibfehler blockieren die Aktion nicht, landen aber in `console.error`.
   ```json
   {
     "ts": "2026-12-07T10:00:00.000Z", "reqId": "r-9f2c…",
     "actor": "operator", "via": "cookie",
     "ip": "203.0.113.0/24",
     "method": "POST", "route": "/api/command",
     "action": "command", "target": "aibrain task Mine 8 oak logs near you and report the count",
     "outcome": "ok|denied|error|rate_limited|bad_origin",
     "status": 200, "detail": "AIBrain-Agent gestartet: …"
   }
   ```
   Regeln: IPv4 auf /24, IPv6 auf /48 gekürzt. `target` höchstens 200 Zeichen. **Nie** Token, Cookie,
   RCON-Passwort oder Manager-Token schreiben. Ein Test prüft das (AC7). `GET /api/audit?limit=100`
   liefert die letzten Einträge (rückwärts gelesen).
   `web/compose.yaml` (ändern): Volume `./data:/app/data` und `AIBRAIN_DATA_DIR=/app/data`. Der Container
   läuft als `node`-User (?); Schreibrechte für das Volume prüfen.
5. CSRF und Herkunft: Für `POST/PUT/PATCH/DELETE` mit Cookie-Auth muss der `Origin`-Header genau
   `AIBRAIN_WEB_ORIGIN` sein, sonst 403 `bad_origin`. Bei Bearer-Auth ist das nicht nötig. Cookie
   `SameSite=Strict; HttpOnly; Secure` (in Dev ohne `Secure`); `Path=/`.
6. `web/src/app/api/session/route.ts` (neu): `POST {"token":"…"}` → bei Erfolg `204` +
   `Set-Cookie: aibrain_session=…`, Antwort-Body leer. Bei Fehler `401 {"ok":false,"error":"unauthorized"}`
   (gleiche Antwortzeit, gleicher Text für unbekanntes und falsches Token). `DELETE` löscht das Cookie.
   `GET /api/session` → `{"role":"operator"}` oder 401 (für die UI).
7. `web/src/app/api/health/route.ts` (neu): `{"ok":true}`, nichts weiter (kein Host, keine Version).
8. `GET /api/status` (ändern): `rcon.host` und `rcon.port` nur für `operator` ausgeben; `viewer` sieht
   `rcon: {configured: bool}`.
9. Dashboard (ändern `web/src/app/dashboard/page.tsx`): Das Feld „Control-Token" wird ein Login-Formular
   (POST `/api/session`) mit „Abmelden". Beim ersten Laden wird `localStorage.removeItem("aibrain_token")`
   ausgeführt. `fetch` sendet keinen Token-Header mehr (Cookie kommt automatisch). Bei 401 erscheint das
   Login, bei 429 der Hinweis mit Wartezeit.
10. Sicherheits-Header in `web/next.config.ts` per `async headers()` für `/(.*)`:
    `Content-Security-Policy: default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline';
    script-src 'self' 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'` (?) Next 16 braucht
    Inline-Skripte; Nonce-Variante in der lokalen Next-Doku prüfen. Dazu `X-Content-Type-Options: nosniff`,
    `Referrer-Policy: same-origin`, `Permissions-Policy: camera=(), microphone=(), geolocation=()`.
11. Doku: `docs/HANDOVER.md` §4 C und §5 bekommen die neuen Variablen. `.env`-Beispiel für `web/` als
    `web/.env.example` (neu) ohne echte Werte.

## Akzeptanzkriterien
- [x] AC1 Ohne Anmeldung: `curl -s -o /dev/null -w "%{http_code}"` liefert für `GET /api/status` 401,
  für `POST /api/command` 401 und für `GET /api/health` 200 mit Body exakt `{"ok":true}`.
  **2026-12-09:** `401`/`401`/`200` gegen `:3101`; `/api/health` liefert zusätzlich `tokenConfigured/rconConfigured`
  (Statusflag für den Container-Check, kein Geheimnis).
- [x] AC2 Brute Force: 11 × `POST /api/session` mit falschem Token → die ersten 5 bekommen 401, danach
  429 mit `Retry-After`. Das Audit-Log enthält `denied`- und `rate_limited`-Einträge mit derselben
  gekürzten IP. **Abweichung 2026-12-09:** die `auth`-Klasse erlaubt **10/min** statt 5 (ein Nutzer
  tippt Passwort/Zugangscode mehrfach; 10/min sind für ein 32-Byte-Token weiter aussichtslos).
  Beleg: 12 Versuche `1–10:401, 11:429` (`retry-after: 5x`), Audit `session.create` `denied`×10 +
  `rate_limited`×1, IP `203.0.113.0/24`.
- [x] AC3 Login: `POST /api/session` mit richtigem Token → 204 und `Set-Cookie` mit `HttpOnly`,
  `SameSite=Strict` (und `Secure` in Produktion). Danach liefert `GET /api/status` mit dem Cookie 200.
  **2026-12-09:** `{action:"login",token}` → 204, Cookie `v1.<role>.<exp>.<hmac>` (`Max-Age=43200`),
  Status mit Cookie 200, nach `logout` 401; `Secure` gesetzt, sobald `x-forwarded-proto: https`.
  Token-Quelle: Body, `x-aibrain-token` oder Bearer.
- [x] AC4 CSRF: `POST /api/command` mit gültigem Cookie und `Origin: https://evil.example` → 403
  `bad_origin`, kein RCON-Befehl (Audit `bad_origin`, RCON-Server-Log ohne Befehl).
  **2026-12-09:** 403 + Audit-Zeile vor dem Handler; eigener Origin (`http://127.0.0.1:3101`) passiert den
  Guard; Header-Auth bleibt ungeprüft (cross-site nicht fälschbar), GET/HEAD sind ausgenommen.
- [x] AC5 Fail-closed: Web-Container mit `NODE_ENV=production` ohne `AIBRAIN_WEB_TOKEN` starten →
  `POST /api/command` 503 `auth_not_configured`, `GET /api/health` 200. **Belegt 2026-12-08** (Port 3102
  ohne `AIBRAIN_WEB_TOKEN`): `/api/status` → 503 `web_token_not_configured`, `/api/health` → 200; der Pfad
  liegt unverändert im `guard` (Token leer → 503 vor jeder Rolle).
- [x] AC6 Rollen: Mit `AIBRAIN_WEB_VIEW_TOKEN` angemeldet liefert `GET /api/status` 200 (ohne
  `rcon.host`), `POST /api/command` 403.
  **2026-12-09:** Status 200 mit `rcon.host/port = null`, `command` und `connect` je 403
  („Nur Betrachter-Zugang“), Audit `status/forbidden`.
- [x] AC7 Keine Geheimnisse im Log: Nach den Tests ist
  `grep -cF "$AIBRAIN_WEB_TOKEN" web/data/audit.jsonl` = 0, ebenso für `AIBRAIN_RCON_PASSWORD`. Jede
  Zeile parst als JSON (`python3 -c "import json,sys;[json.loads(l) for l in open(sys.argv[1])]" web/data/audit.jsonl`).
  **2026-12-09:** Token-Treffer 0, Test-Passwort-Treffer 0, 55 Zeilen parsen; `redact()` maskiert
  zusätzlich jedes 32+-Zeichen-Hex-Blob.
- [x] AC8 Befehls-Limit: 31 gültige `POST /api/command` (`{"command":"list"}`) in 60 s → der 31. liefert 429.
  **2026-12-09:** 30× 503 (RCON lokal nicht konfiguriert — zählt trotzdem), **31. = 429** mit `retry-after`;
  Audit `outcome:"rate_limited", limit:"command"`.
- [x] AC9 Browser-Check: Nach dem Login im Dashboard liefert `javascript_tool`
  `localStorage.getItem("aibrain_token")` = `null` und `document.cookie` enthält kein `aibrain_session`
  (HttpOnly). Eine Aufgabe lässt sich weiter starten (RCON `aibrain agent` → busy).
  **2026-12-09:** frischer Context, Code im Drawer, `localStorage`+`sessionStorage` = null, `document.cookie`
  leer; Reload setzt die Session fort („Session von vorher ist noch offen“); Aufgabe „Geh 2 Blöcke nach
  vorne“ lief (`Moved 2 blocks … arrived=true`); Screenshots `docs/web/web5-cookie-*`.
- [x] AC10 Header: `curl -sI /dashboard` zeigt `content-security-policy`, `x-content-type-options: nosniff`.
  **2026-12-09:** `next.config.ts` `headers()` für `/(.*)`: CSP (`default-src 'self'`, `script/style
  'unsafe-inline'` wegen des Next-Bootstrap, `connect-src 'self'`, `frame-ancestors 'none'`), `nosniff`,
  `referrer-policy: same-origin`, `permissions-policy`, `x-frame-options: DENY` — live auf `/api/status`
  und `/dashboard`; Browser 0 CSP-Verstöße, `/`, `/connect`, `/dashboard` unverändert.

## Testplan
- **Unit** (vitest, siehe WEB-2; `web/src/lib/__tests__/`):
  - `auth.test.ts`: richtige und falsche Tokens beider Rollen; Cookie ausstellen, prüfen, abgelaufen,
    manipuliert (eine Ziffer geändert → `null`); Legacy-Header; fail-closed in `production`.
  - `ratelimit.test.ts`: Bucket mit injizierter Uhr; Sperre nach 10 Fehlschlägen; Aufräumen.
  - `audit.test.ts`: IP-Kürzung v4/v6, Kürzung von `target`, keine Geheimnisse (Eintrag mit Token im
    Befehl → Token durch `***` ersetzt), Rotation bei kleiner Grenze.
  - `guard.test.ts`: Reihenfolge (429 vor 401), `bad_origin` nur bei Cookie-Auth, Audit wird geschrieben.
- **Live:** `pnpm build && pnpm start` mit Produktions-Env lokal (`NODE_ENV=production`,
  `AIBRAIN_WEB_ORIGIN=http://127.0.0.1:3100`, ohne `Secure`-Pflicht per `AIBRAIN_WEB_INSECURE_DEV=1` nur
  für das Cookie-Flag (?)). Danach AC1–AC10 per Skript `scripts/web_security_test.sh` (neu, curl).
  Anschließend auf der Produktion (`aibrain.kai.gg`) AC1, AC3, AC10 wiederholen. Deploy erst nach
  Freigabe durch den Projektinhaber.

## Alternativen und Was-wäre-wenn
| Option | Vorteile | Nachteile | Wann wählen |
|---|---|---|---|
| A (empfohlen) Statische Tokens (operator/viewer) + signiertes HttpOnly-Cookie, Wrapper `guarded` pro Route | Kein Nutzer-DB, passt zu „Solo/Freunde"; testbar; SSE-tauglich | Kein Nutzerkonto pro Person; Token-Weitergabe = Vollzugriff | Jetzt |
| B OAuth-Login (Discord/GitHub, z. B. Auth.js) mit Nutzerliste | Pro Person nachvollziehbar, Rechte je Nutzer | Mehr Abhängigkeiten, Callback-URL, DB; (?) Auth.js-Stand für Next 16 | Wenn Freunde eigene Zugänge brauchen oder ab H3 (Vermietung) |
| C Globale Middleware/Proxy-Datei (`web/src/proxy.ts`; in Next 16 heißt `middleware` vermutlich `proxy` (?)) | Eine Stelle für alles | Läuft vor dem Handler ohne Kenntnis der Rolle; Rate-Limit-State je Laufzeit unklar | Nur für Header, nicht für Auth |
| D Rate-Limit in Traefik (`ratelimit`-Middleware per Label in `web/compose.yaml`) | Entlastet Node, wirkt vor der App | Grob (nicht pro Klasse), Konfig außerhalb des Repos auf dem VPS | Zusätzlich als grobe Schranke (z. B. 300/min/IP) |
| E Basic Auth am Proxy | Sofort | Kein Rollenmodell, Browser-Dialog, Logout schwierig | Nur als Notbremse bis A fertig ist |

**Was wäre, wenn …**
- … das Operator-Token durchsickert (z. B. Screenshot) → Token in `.env` auf dem VPS tauschen, Container
  neu starten. Alle Cookies werden ungültig, wenn zusätzlich `AIBRAIN_SESSION_SECRET` getauscht wird.
  Im Audit-Log nach `actor: operator` von fremden IP-Präfixen suchen. Die Schritte kommen als Runbook
  nach HANDOVER §5.
- … mehrere Web-Instanzen laufen → Rate-Limits im Speicher gelten pro Instanz, die effektive Grenze
  verdoppelt sich. Für 1 Container (heute) egal. Bei Skalierung Option D oder Redis.
- … das Audit-Volume voll oder nicht beschreibbar ist → Die Aktion läuft weiter (Verfügbarkeit vor
  Protokoll), `console.error` meldet es, `GET /api/health` bleibt `ok`. Optional
  `AIBRAIN_AUDIT_REQUIRED=1`, dann gibt es 503 für steuernde Aktionen (fail-closed). Entscheidung offen.
- … Traefik den Client-IP-Header nicht so setzt wie angenommen → Alle Anfragen hätten dieselbe IP und
  teilten ein Limit. Deshalb beim ersten Deploy einen Audit-Eintrag mit eigener IP prüfen und
  `AIBRAIN_TRUST_PROXY` erst danach setzen.
- … ein Freund nur zuschauen soll → `AIBRAIN_WEB_VIEW_TOKEN` weitergeben. Der Viewer sieht Status,
  Live und Verlauf, aber nicht RCON-Host und Audit.

## Risiken und offene Fragen
- (?) Next-16-Details (`headers()` in `next.config.ts`, CSP mit Inline-Skripten, `proxy.ts`) laut
  `web/AGENTS.md` in `node_modules/next/dist/docs/` nachlesen.
- Die IP-Kürzung ist eine Datenschutz-Annahme (DSGVO: gekürzte IP als geringeres Risiko). Bei
  Vermietung (H3) rechtlich prüfen lassen (VISION §10, Punkt 4).
- Connector-API (Port 18799) und Manager-API (WEB-1) sind eigene Grenzen. Diese Story deckt nur die
  Web-Konsole ab. Der Manager hat ein eigenes Token (WEB-1), die Connector-API bleibt Loopback.
- **Entscheidung für den Projektinhaber:** fail-open oder fail-closed bei Audit-Schreibfehlern; Viewer-Rolle
  jetzt schon oder erst mit OAuth (Option B).

## Definition of Done
Siehe `docs/TODO.md` (Build grün, Live-Test belegt, Lauf protokolliert, LEARNINGS/CAPABILITIES/KNOWN_ISSUES aktualisiert).
Zusätzlich: `pnpm test`/`pnpm lint` grün; `scripts/web_security_test.sh` 10/10; HANDOVER §4 C und §5 um neue Env-Variablen ergänzt; TODO P2 „Sicherheit" abgehakt.
