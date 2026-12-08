# CON-1 · Microsoft-Login für Online-Mode-Server

| Feld | Wert |
|---|---|
| **Epic** | Connector (CON) |
| **Priorität** | P1 |
| **Horizont** | H1 (Voraussetzung für H2 „Companion auf dem eigenen privaten Server mit `online-mode=true`") |
| **Aufwand** | L (3–5 Tage, davon ½ Tag Azure-App-Freigabe abwarten) |
| **Abhängig von** | – (CON-8 erleichtert den Test, ist aber keine Voraussetzung) |
| **Quelle** | TODO P1-1, KNOWN_ISSUES #3, TODO „Offene Entscheidungen" 1, BACKLOG #9 („niemals Nutzerpasswörter speichern") |
| **Status** | in Arbeit — **Alternativweg ohne Azure-App implementiert (2026-12-08)** |

## User Story
Als Besitzer eines privaten Servers mit `online-mode=true` möchte ich den Companion einmalig mit einem
Microsoft-Konto anmelden (Code im Browser eingeben), damit der Connector-Client meinem Server wie ein
normaler Spieler beitritt und nach Neustarts ohne erneuten Login wieder joint.

## Ausgangslage (Ist-Zustand)
- `scripts/launch_fabric.py` (`main()`, Zeilen 87–106) startet `KnotClient` mit
  `--username <args.username> … --accessToken 0`. Es gibt weder `--uuid` noch `--xuid`/`--clientId`.
- Der 26.3-Client kennt laut Argument-Strings in `net.minecraft.client.main.Main` (geprüft mit
  `javap -c` auf `connector/versions/26.3/26.3.jar`) die Optionen `username`, `uuid`, `accessToken`,
  `xuid`, `clientId`, aber **kein `userType` mehr**. `--userType msa` aus TODO P1-1 wäre ein unbekanntes
  Argument und würde ignoriert (?, Verhalten bei unbekannten Optionen nicht live geprüft).
- `net.minecraft.client.User` hat den Konstruktor
  `User(String name, UUID profileId, String accessToken, Optional<String> xuid, Optional<String> clientId)`.
- Auf einem `online-mode=true`-Server ruft der Client beim Join `sessionserver.mojang.com/…/join` mit
  Access-Token und Profil-UUID auf. Mit Token `0` scheitert das (KNOWN_ISSUES #3: 401 / „Invalid session").
- Alle Tests laufen bisher gegen `online-mode=false` (`docker-compose.yml`: `ONLINE_MODE: "FALSE"`).
- Docker: `connector/docker/entrypoint.sh` ruft `launch_fabric.py` mit `CONNECTOR_USERNAME`; das
  Volume `./connector:/connector` ist der einzige persistente Ort des Containers.

## Ziel (Soll-Zustand)
- `python3 scripts/msa_login.py --account bot1` zeigt einen Link und Code (Device-Code-Flow). Der Mensch
  meldet sich im Browser an, das Skript speichert die Tokenkette verschlüsselt-lesbar nur für den
  Besitzer (`chmod 600`) unter `connector/auth/bot1.json`.
- `launch_fabric.py --account bot1 --server host:port` holt vor dem Start ein gültiges
  Minecraft-Token (Refresh, wenn nötig) und startet den Client mit echtem Namen, UUID und Token.
- Der Connector joint `online-mode=true`-Server; `/list` zeigt den echten Profilnamen.
- Rejoin und Neustart innerhalb der Refresh-Token-Laufzeit brauchen **keinen** neuen Login.
- Kein Passwort wird je eingegeben, gespeichert oder geloggt. Kein Token erscheint in Logs, `ps` oder `/state`.

## Umsetzung

### Hintergrund: die Tokenkette (Quellen unten)
1. **Device-Code** — `POST https://login.microsoftonline.com/consumers/oauth2/v2.0/devicecode`
   (`application/x-www-form-urlencoded`): `client_id=<AZURE_CLIENT_ID>&scope=XboxLive.signin offline_access`.
   Antwort: `device_code`, `user_code`, `verification_uri`, `expires_in` (Default 900 s), `interval`, `message`.
2. **Token-Polling** — `POST …/consumers/oauth2/v2.0/token`:
   `grant_type=urn:ietf:params:oauth:grant-type:device_code&client_id=…&device_code=…`, alle `interval`
   Sekunden. Fehler `authorization_pending` → weiter warten; `slow_down` → Intervall +5 s;
   `authorization_declined`, `expired_token`, `bad_verification_code` → abbrechen.
   Erfolg: `access_token` (ca. 1 h), `refresh_token`.
3. **Refresh** — gleicher Token-Endpunkt mit `grant_type=refresh_token&refresh_token=…&client_id=…&scope=XboxLive.signin offline_access`.
   Microsoft liefert dabei meist ein **neues** Refresh-Token, das das alte ersetzt.
4. **Xbox Live** — `POST https://user.auth.xboxlive.com/user/authenticate`, `Content-Type: application/json`:
   ```json
   {"Properties":{"AuthMethod":"RPS","SiteName":"user.auth.xboxlive.com","RpsTicket":"d=<ms_access_token>"},
    "RelyingParty":"http://auth.xboxlive.com","TokenType":"JWT"}
   ```
   Antwort: `Token`, `NotAfter`, `DisplayClaims.xui[0].uhs`.
5. **XSTS** — `POST https://xsts.auth.xboxlive.com/xsts/authorize`:
   ```json
   {"Properties":{"SandboxId":"RETAIL","UserTokens":["<xbl_token>"]},
    "RelyingParty":"rp://api.minecraftservices.com/","TokenType":"JWT"}
   ```
   HTTP 401 mit `XErr`: 2148916233 (kein Xbox-Profil), 2148916235 (Land gesperrt), 2148916236
   (Altersprüfung KR), 2148916238 (Kinderkonto ohne Familie), 2148916227 (gesperrt).
6. **Minecraft** — `POST https://api.minecraftservices.com/authentication/login_with_xbox`
   `{"identityToken":"XBL3.0 x=<uhs>;<xsts_token>"}` → `access_token` (Bearer, `expires_in` 86400).
7. **Besitz** — `GET https://api.minecraftservices.com/entitlements/mcstore` (Bearer). Leeres `items` → Konto besitzt Java nicht.
8. **Profil** — `GET https://api.minecraftservices.com/minecraft/profile` → `id` (UUID ohne Bindestriche), `name`.
   `{"error":"NOT_FOUND"}` → kein Java-Profil (Game-Pass-Konten müssen einmal im offiziellen Launcher einen Namen wählen).

### Schritt 1 — Azure-App registrieren (einmalig, Projektinhaber)
1. Entra-ID-App „AIBrain Connector" anlegen: *Personal Microsoft accounts only*, *Allow public client flows = Yes*,
   kein Secret, keine Redirect-URI nötig (Device-Code).
2. Weil die App nach Mai 2023 angelegt wird, Minecraft-API-Zugriff über das Formular
   `https://aka.ms/mce-reviewappid` beantragen. Bis zur Freigabe scheitert Schritt 6 (Status (?)).
3. Die `client_id` ist **kein Geheimnis**, gehört aber nicht fest in den Code: `.env`-Schlüssel
   `AIBRAIN_MSA_CLIENT_ID` (gelesen über `scripts/mcenv.py`, `load_env`).

### Schritt 2 — `scripts/msa_auth.py` (neu anzulegen, nur Standardbibliothek)
Reine Funktionen plus ein kleiner HTTP-Wrapper, damit sie ohne Netz testbar sind:
```python
@dataclass
class TokenChain:
    account: str            # lokaler Schlüssel, z. B. "bot1"
    ms_refresh_token: str
    ms_access_token: str
    ms_expires_at: float    # epoch s
    mc_access_token: str
    mc_expires_at: float
    uuid: str               # mit Bindestrichen
    name: str               # echter Profilname
    xuid: str | None        # aus XSTS DisplayClaims.xui[0].xid, falls vorhanden (?)

def start_device_code(client_id: str, post=http_post) -> dict          # Schritt 1
def poll_device_code(client_id, device: dict, post=http_post, sleep=time.sleep) -> dict  # Schritt 2
def refresh_ms(client_id, refresh_token, post=http_post) -> dict       # Schritt 3
def minecraft_login(ms_access_token, post=http_post, get=http_get) -> TokenChain-Teile  # Schritte 4–8
def ensure_valid(chain: TokenChain, client_id, now=time.time, ...) -> TokenChain
    # mc-Token gültig > 10 min → unverändert; sonst MS-Refresh + Schritte 4–8; Fehler → AuthError(kind)
def load_chain(path: Path) -> TokenChain | None
def save_chain(path: Path, chain: TokenChain) -> None   # atomar (tmp + os.replace), chmod 600
class AuthError(Exception): kind ∈ {"declined","expired","no_xbox","child","region","not_owned",
                                    "no_profile","app_not_approved","refresh_invalid","network"}
```
- Speicherort: `connector/auth/<account>.json` (liegt in `connector/`, das schon über `.gitignore` Zeile 60 ff.
  teilweise ignoriert ist; **`connector/auth/` zusätzlich explizit in `.gitignore`** eintragen).
- Format (Version für spätere Migration):
  ```json
  {"version":1,"account":"bot1","name":"BlockmateKai","uuid":"0f3c…-…","xuid":"2535…",
   "ms":{"refresh_token":"…","access_token":"…","expires_at":1765100000},
   "mc":{"access_token":"…","expires_at":1765186400},
   "updated_at":"2026-12-07T10:00:00Z"}
  ```
- Ein Dateilock (`fcntl.flock` auf `<account>.json.lock`) verhindert, dass zwei Prozesse gleichzeitig
  refreshen und sich das rotierte Refresh-Token gegenseitig ungültig machen.
- Logging: nie Tokenwerte; nur `name`, `uuid`, Ablaufzeiten.

### Schritt 3 — `scripts/msa_login.py` (neu, CLI für den Menschen)
```
python3 scripts/msa_login.py --account bot1            # Device-Code, speichert Kette
python3 scripts/msa_login.py --account bot1 --status   # name, uuid, mc/ms-Ablauf, nie Tokens
python3 scripts/msa_login.py --account bot1 --logout   # löscht Datei
```
Ausgabe beim Login (stdout, eine Zeile maschinenlesbar für spätere Weitergabe an Web/Telegram):
```json
{"event":"device_code","verification_uri":"https://www.microsoft.com/link","user_code":"ABCD-EFGH","expires_in":900}
```
Danach Polling; Endausgabe `{"event":"logged_in","name":"…","uuid":"…"}` oder `{"event":"error","kind":"no_xbox","detail":"…"}`. Exit-Codes: 0 ok, 2 Nutzerabbruch/Ablauf, 3 Konto ungeeignet, 4 App nicht freigegeben, 5 Netz.

### Schritt 4 — `scripts/launch_fabric.py` erweitern
- Neues Argument `--account NAME` (gegenseitig exklusiv zu `--username`; ohne `--account` bleibt das
  heutige Offline-Verhalten mit `--accessToken 0` exakt erhalten).
- Mit `--account`: `chain = ensure_valid(load_chain(...))`; bei `AuthError` Exit ≠ 0 mit
  `{"event":"error","kind":…}` auf stderr. **Kein** Fallback auf Offline-Token.
- Spielargumente: `--username chain.name --uuid chain.uuid --accessToken chain.mc_access_token`
  (+ `--xuid` wenn vorhanden). `--userType` **nicht** übergeben (siehe Ausgangslage).
- Token nicht in der sichtbaren Kommandozeile: die Spielargumente in eine Java-Argumentdatei
  (`connector/auth/.launch-<pid>.args`, `chmod 600`) schreiben und `java … @<argfile>` aufrufen; Datei nach
  5 s löschen (der JVM-Launcher hat sie dann gelesen). (?) Live prüfen, dass `ps -ef` den Token nicht zeigt.
- Der Minecraft-Token gilt 24 h. Ein Client, der länger läuft, braucht beim nächsten **Reconnect** ein
  frisches Token, sonst scheitert der Session-Join. Lösung in dieser Story: `launch_fabric.py` startet den
  Client nach Exit neu (Supervisor-Schleife `--restart-on-exit`, mit frischem `ensure_valid`), und der
  Client beendet sich selbst, wenn ein Rejoin mit „Invalid session"/„Failed to verify username" scheitert
  (Kick-Text-Erkennung in CON-6; bis dahin: `docker compose restart connector`).

### Schritt 5 — Docker
- `connector/docker/entrypoint.sh`: wenn `CONNECTOR_ACCOUNT` gesetzt ist, `--account "$CONNECTOR_ACCOUNT"`
  statt `--username` übergeben; `AIBRAIN_MSA_CLIENT_ID` aus der Compose-Env durchreichen.
- Login einmalig auf dem Host oder per `docker compose run --rm connector python3 /app/scripts/msa_login.py --account bot1`
  (schreibt nach `/connector/auth/`, also ins Volume).

### Schritt 6 — Account-Strategie (Doku, keine Logik)
In `docs/CONNECTOR.md` einen Abschnitt „Konten" ergänzen: **ein gekauftes Java-Konto pro gleichzeitig
laufendem Bot**. Ein Konto kann nur eine Session gleichzeitig halten; ein zweiter Join mit demselben Konto
kickt den ersten („You logged in from another location"). Der Bot bekommt einen normalen Spielernamen
(VISION: keine Bot-Kennzeichnung).

## Akzeptanzkriterien
- [ ] AC1 Unit: `python3 -m unittest scripts/test_msa_auth.py` grün (alle Fälle aus dem Testplan).
- [ ] AC2 Ein Testserver mit `ONLINE_MODE: "TRUE"` (Compose-Override, Whitelist mit **Online**-UUID des Kontos):
      `python3 scripts/launch_fabric.py --account bot1 --server <host>:25565` → RCON `list` zeigt den Profilnamen
      aus `msa_login.py --status`; `curl :18799/state` liefert `"inGame":true` und denselben `name`.
- [ ] AC3 RCON `data get entity <name> UUID` ergibt dieselbe UUID wie `--status` (Int-Array-Darstellung umgerechnet).
- [ ] AC4 Client beenden, nach ≥ 1 h neu starten: Join ohne neuen Device-Code; `connector/auth/bot1.json` hat ein neues `mc.expires_at`.
- [ ] AC5 `ps -ef | grep KnotClient` und `connector/client/logs/latest.log` enthalten den Wert von `mc.access_token` nicht
      (Prüfskript vergleicht Substring, gibt nur `found`/`not found` aus).
- [ ] AC6 `ls -l connector/auth/bot1.json` zeigt `-rw-------`; `git status --porcelain connector/auth` ist leer.
- [ ] AC7 Ohne `--account` startet der Connector unverändert gegen den Offline-Docker-Server (Regression: `list` zeigt `headlessbot`).

## Testplan
- **Unit:** `scripts/test_msa_auth.py` (unittest, wie `scripts/test_mcenv.py`), HTTP über injizierte `post`/`get`-Fakes:
  - Polling: `authorization_pending` ×2 → Erfolg; `slow_down` erhöht das Intervall; `expired_token` → `AuthError("expired")`.
  - XSTS 401 mit jedem XErr-Code → richtige `kind`.
  - `login_with_xbox` 403 → `AuthError("app_not_approved")` (?, genauer Status bei nicht freigegebener App unbelegt; Test auf 401/403 beide).
  - Entitlements leer → `not_owned`; Profil `NOT_FOUND` → `no_profile`.
  - `ensure_valid`: gültiges mc-Token → kein HTTP-Aufruf; abgelaufen → genau ein Refresh, neues Refresh-Token gespeichert.
  - `save_chain`: Dateirechte 0o600, atomar (kein halbes JSON nach simuliertem Abbruch).
- **Live:**
  1. Compose-Override `docker-compose.online.yml` (neu, nur für den Test): `ONLINE_MODE: "TRUE"`, `ENFORCE_SECURE_PROFILE: "TRUE"`, Whitelist aus.
  2. `python3 scripts/msa_login.py --account bot1` → Code im Browser eingeben (Mensch).
  3. `python3 scripts/launch_fabric.py --account bot1 --server 127.0.0.1:25566 --port 18799`.
  4. `python3 scripts/rcon.py "list"` → Name erscheint; `curl -s :18799/chat?text=hallo` → Serverlog `<Name> hallo`
     (belegt, dass Chat-Signatur mit dem echten Profil funktioniert).
  5. Lauf in `state/runs.jsonl` als `connector-online-join` protokollieren.

## Alternativen und Was-wäre-wenn
| Option | Vorteile | Nachteile | Wann wählen |
|---|---|---|---|
| **A (empfohlen):** eigenes Python-Modul mit Device-Code + eigener Azure-App | Keine neue Abhängigkeit, volle Kontrolle über Cache/Locks, passt zu `launch_fabric.py` und Docker | Azure-Freigabe durch Mojang nötig (Wartezeit unbekannt), Tokenkette selbst pflegen | Standard |
| B: Java-Bibliothek `net.raphimc:MinecraftAuth` (Predefined Flow `JAVA_DEVICE_CODE_LOGIN`, `toJson`/`fromJson`, `refresh`) in einem kleinen Java-Hilfsprogramm | Bewährt, deckt Refresh/Serialisierung ab, nutzt (laut README) eine bereits zugelassene Client-ID | Fremde Client-ID statt eigener App (Abhängigkeit von Dritten, Regeln unklar (?)), zusätzliches Jar im Launch-Pfad | Wenn die Azure-Freigabe abgelehnt wird oder lange dauert |
| C: HeadlessMC (`headlessmc login`, `account refresh`) nur für die Anmeldung, Token exportieren | Fertiger Device-Code-Login und Refresh | Kein dokumentierter Export der Tokens für einen fremden Start; 26.3-Unterstützung unbelegt (?) | Nur als Notlösung für einen einmaligen Test |
| D: Token aus dem offiziellen Launcher des Nutzers übernehmen | Kein Azure-Aufwand | Fragil, verstößt gegen den Grundsatz „keine fremden Zugangsdaten anfassen", 24-h-Ablauf | Nicht wählen |

Account-Strategie (TODO „Offene Entscheidungen" 1):
| Option | Bewertung |
|---|---|
| **Ein eigenes gekauftes Konto pro Bot (empfohlen)** | Einzige saubere Lösung: eine Session pro Konto, eigener Name, Skin, Whitelist-Eintrag |
| Konto des Spielers selbst | Spieler und Bot kicken sich gegenseitig; nur für „Bot spielt statt mir" |
| Ein Konto, mehrere Bots | Technisch unmöglich gleichzeitig (Session-Kick) |

**Was wäre, wenn …**
- … Mojang die Azure-App nicht oder erst nach Wochen freigibt → Option B für die Entwicklung, Story bleibt offen, bis eine eigene App freigegeben ist; Entscheidung beim Projektinhaber.
- … das Refresh-Token ungültig wird (Passwort geändert, 90 Tage ungenutzt (?), Nutzer widerruft die App) → `AuthError("refresh_invalid")`, Connector startet **nicht** offline, sondern meldet `{"event":"login_required"}`; Web/Telegram zeigt neuen Device-Code (WEB-Epic).
- … der Server `enforce-secure-profile=true` hat → der Client holt sich Profil-Schlüssel selbst mit dem Minecraft-Token; Live-Schritt 4 (Chat) prüft das ausdrücklich. Scheitert es, Kicktext in `/state.detail` übernehmen (CON-6).
- … zwei Container dasselbe Konto nutzen → zweiter Join kickt den ersten; `launch_fabric.py` hält pro Konto eine Lockdatei `connector/auth/<account>.running` (PID) und verweigert den zweiten Start.
- … der 24-h-Token während einer Sitzung abläuft → laufende Verbindung bleibt bestehen (Session-Join nur beim Verbinden); erst ein Reconnect scheitert und löst den Neustart mit frischem Token aus (Schritt 4).
- … Microsoft drosselt (`slow_down`, HTTP 429) → Intervall verdoppeln, max. 60 s; `ensure_valid` refresht nur, wenn das mc-Token < 10 min Rest hat.

## Risiken und offene Fragen
- (?) Bearbeitungsdauer und Kriterien der Mojang-Freigabe (`aka.ms/mce-reviewappid`).
- (?) Ob 26.3 unbekannte Argumente wie `--userType` still ignoriert oder abbricht; deshalb gar nicht übergeben.
- (?) Ob `xuid`/`clientId` für den Java-Join nötig sind (vermutlich nur Telemetrie); Test mit und ohne.
- Rechtlich: Konten gehören dem Nutzer; Mojang-EULA/Nutzungsbedingungen zu automatisierten Spielern vor H3 prüfen lassen (VISION §10.4).
- Token-Dateien sind Zugangsdaten: nie in Backups/Uploads der Web-Plattform ohne Verschlüsselung (Hosting H3).

## Definition of Done
Siehe `docs/TODO.md` (Build grün, Live-Test belegt, Lauf protokolliert, LEARNINGS/CAPABILITIES/KNOWN_ISSUES aktualisiert).
Zusätzlich: KNOWN_ISSUES #3 auf „behoben" mit Beleg, `docs/CONNECTOR.md` Abschnitte „Starten" und „Konten" aktualisiert.

**Quellen:**
[minecraft.wiki – Microsoft authentication](https://minecraft.wiki/w/Microsoft_authentication) ·
[Microsoft Learn – OAuth 2.0 device authorization grant](https://learn.microsoft.com/en-us/entra/identity-platform/v2-oauth2-device-code) ·
[RaphiMC/MinecraftAuth](https://github.com/RaphiMC/MinecraftAuth) ·
[HeadlessMC](https://github.com/headlesshq/headlessmc)

## Alternativweg ohne Azure-App (zum schnellen Testen)

Ziel: online-mode heute testen, ohne eine Azure-App zu registrieren. Zwei Wege sind implementiert:

| Weg | Wie | Gültigkeit |
|---|---|---|
| **Token aus laufendem Launcher** | Minecraft einmal über den offiziellen Launcher starten (Reiter „Installationen" reicht), dann `python3 scripts/mc_account_import.py --from-process` — liest `--accessToken/--uuid` aus dem Java-Prozess | ~24 h |
| **PrismLauncher-Import** | In Prism/MultiMC mit dem Microsoft-Konto anmelden, dann `python3 scripts/mc_account_import.py --from-prism` | bis Token-Ablauf |

Danach startet der Connector mit echtem Login:

```bash
python3 scripts/launch_fabric.py --account-file ~/.secrets/mc-account.json --server mc.kai.gg:25565
```

`launch_fabric.py` übergibt jetzt `--accessToken` und `--uuid` (vorher hart `0`). Zusätzlich existiert
`scripts/ms_login.py` (MSAL-Device-Code) — der alte öffentliche Client `00000000402b5328` wird von
Microsoft inzwischen abgelehnt (`AADSTS700016`), das Skript ist erst mit eigener Azure-Client-ID nutzbar.

Grenzen: Token läuft nach ~24 h ab (kein Refresh im Testweg); für Dauerbetrieb bleibt die eigene
Azure-App nötig (CON-1, originaler Plan).
