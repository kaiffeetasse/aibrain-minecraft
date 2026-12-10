# CON-2 · Fremdserver-Modus (ohne Mod, ohne RCON)

## Warum diese Story existiert

Der PO hat gefragt: „warum fragt ihr nach RCON, wir wollten doch auch Fremdserver?" Berechtigt —
RCON ist **nur** für den Mod-Weg nötig. Auf einem fremden Server (Kumpel, Hypixel, Aternos) gibt es
kein RCON und keine Mod, also muss dort ein **echter Minecraft-Client** spielen, den wir steuern.

## Die zwei Wege (bewusst getrennt)

| | Eigener Server | Fremder Server |
|---|---|---|
| Voraussetzung | Blockmate-Mod + `enable-rcon` | Microsoft-Minecraft-Account |
| Steuerung | RCON (Server-seitig, präzise) | Client-Agent (Tastatur/Maus im echten Client) |
| Status | **verfügbar** | **Beta — Login fehlt (CON-1)** |
| UI | Adresse + Server-Passwort | Adresse + „Mit Microsoft anmelden" |

Die Startseite hat dafür jetzt einen Umschalter „Eigener Server / Fremder Server (Beta)". Im
Fremd-Modus wird **kein RCON-Passwort** verlangt; stattdessen erklärt die Seite ehrlich, dass der
Microsoft-Login noch nicht freigeschaltet ist.

## Was für die Beta fehlt

1. **Login**: ein gültiger Microsoft-Account-Token (CON-1). Optionen:
   - Import einer Launcher-Account-Datei (PrismLauncher/MultiMC `accounts.json`, Refresh-Token) und
     Token-Erneuerung mit der Client-ID des Launchers
   - eigene (kostenlose) Azure-App als Device-Code-Client
2. **Client-Start pro Session**: `scripts/launch_fabric.py` startet den headless Client; er braucht
   eine Session-Zuordnung (Server-Adresse, Bot-Name, Account) und einen Health-Check („ist der Bot
   im Server?").
3. **Steuerung**: der Client-Agent bekommt dieselben Werkzeuge, aber über Client-Pakete statt
   Server-API (Bewegung, Abbauen, Inventar). Das ist der Kern von CON-1/M1 und deutlich langsamer
   als der Mod-Weg — ehrlich kommunizieren („Beta, weniger präzise").

## Akzeptanzkriterien

- [x] Startseite unterscheidet die zwei Wege sichtbar
- [x] Fremd-Modus verlangt kein RCON-Passwort
- [ ] Fremd-Modus: „Mit Microsoft anmelden" (Device-Code oder Launcher-Import), Token wird erneuert
- [ ] Session startet einen echten Client und zeigt „Bot ist auf dem Server" (Name in der Spielerliste)
- [ ] Fremd-Modus kann eine Aufgabe ausführen (mind. `gather_wood`), Ergebnis im Chat
- [ ] Klarer Hinweis auf Grenzen (Genauigkeit, Tempolimit, keine RCON-Funktionen wie `/aibrain`)

## Nicht-Ziele

- Kein Bypass von Server-Regeln: der Client verhält sich wie ein normaler Spieler, inklusive
  Anti-Cheat-Grenzen. Keine Paket-Manipulation, kein „Nuker".
