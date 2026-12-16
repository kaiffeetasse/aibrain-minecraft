# Plan: Gehirn, Chat, Web-Oberfläche und mitspielen (Schritt 4 und 5)

**Ziel:** Kai startet Blockmate mit einem Befehl auf einem Server, gibt ihm im Chat oder im Browser Aufträge und
sieht im Browser, was er tut.

**Entwurf:** [2026-12-15-skilltree-design.md](../specs/2026-12-15-skilltree-design.md), Abschnitt „Aufträge: Web, Chat
und mehrere Bots“. Vorgezogen am 16.12.2026 auf Wunsch von Kai, Schritt 3 läuft danach nach und nach weiter.

```
Chat im Spiel ─┐                                      ┌─ Körper (Mod, HTTP nur auf 127.0.0.1)
               ├─ Gehirn (brain/, Python ohne Pakete) ┤
Browser ───────┘   Auftragsbuch, Verstehen, Prüfung   └─ Minecraft-Server
```

## Feste Entscheidungen

- **Nur Standardbibliothek**, in Java (`com.sun.net.httpserver`) wie in Python. Die Oberfläche ist eine HTML-Datei
  ohne Build.
- **Regeln zuerst, Modell zuletzt.** Was die Regeln verstehen, kostet 0 Tokens. Erst sonst fragt das Gehirn einmal ein
  Modell. Das Modell darf nur aus festen Etappen-Arten wählen, jede wird gegen die Liste des Körpers geprüft.
- **Haken setzt nur die Messung** aus `/zustand`, nie eine Meldung. Gemessen wird der Zuwachs, nicht der Bestand.
- **Stopp geht immer vor**, auch während ein Modell antwortet oder etwas in der Warteschlange steht.
- **Aufträge geben nur freigegebene Spieler** (`BLOCKMATE_CHEFS`). Im offenen Chat nur, wenn der Satz mit dem Namen des
  Bots beginnt, sonst per Flüstern.
- **Schnittstelle des Körpers** nur auf `127.0.0.1` und nur mit Token. Ohne Token startet sie nicht.
- **Text aus dem Chat ist fremd.** In der Oberfläche nur als Text, im Modell nur als Frage des Spielers.
- An das Modell gehen weder Spielernamen noch Serveradressen.

## Bausteine

| Datei | Aufgabe |
|---|---|
| `body/.../gg/kai/body/api/Api.java` | HTTP: `GET /zustand`, `GET /gegenstaende`, `GET /ereignisse?seit=N`, `POST /auftrag {id, befehl}`, `POST /stopp`, `POST /chat {text, an}` |
| `body/.../gg/kai/body/api/Order.java` | Zustand des laufenden Befehls ohne Minecraft: läuft, fertig, fehler, gestoppt. Die erste Meldung zählt |
| `body/.../gg/kai/body/api/Events.java` | Ringpuffer mit fortlaufender Nummer |
| `brain/koerper.py` | spricht mit dem Körper |
| `brain/verstehen.py` | Satz wird zu Etappen, Rückfrage oder Absage (`B15`) |
| `brain/planer.py` | Modell als letzter Ausweg, mit Tagesbudget aus `scripts/modelle.py` |
| `brain/auftragsbuch.py` | Aufträge mit Etappen, gespeichert als JSON |
| `brain/arbeiter.py` | arbeitet das Buch ab, misst, erkennt Stillstand (`B16.1`, `B17.1`, `B17.3`) |
| `brain/web.py`, `brain/index.html` | Oberfläche |
| `scripts/mitspielen.py` | startet Client, Gehirn und Oberfläche für einen Server |
| `body/lab/kai.py` | Spieler ohne Client fürs Labor: meldet sich an, chattet, flüstert |

## Etappen

| Art | Befehl an den Körper | Beweis |
|---|---|---|
| `holen` | `get <was> <vorher + anzahl>` | Bestand ist um `anzahl` gewachsen |
| `bringen` | `give <spieler> <was> <rest>` in Runden | Bestand ist um `anzahl` gesunken |
| `gehen` | `goto x y z` | höchstens 3 Blöcke entfernt |
| `kommen` | `goto` zum Spieler | höchstens 5 Blöcke vom Spieler entfernt |
| `folgen` | `follow <spieler>` | keiner, läuft bis „stopp“ |
| `essen` | `food <punkte>` | Essensvorrat ist gewachsen |

## Reihenfolge

1. [x] `Order` und `Events` mit Test, dann `Api`, Butler schweigt bei eingeschalteter Schnittstelle
2. [x] `verstehen.py` mit 20 Beispielsätzen (`B15.1`, `B15.2`)
3. [x] Auftragsbuch und Arbeiter (`B16.1`, `B17.1`, `B17.3`)
4. [x] Oberfläche
5. [x] Labor: Chat rein, Holz raus, Stopp beim Graben (`B16.2`), Unmögliches mit Grund melden (`B17.2`)
6. [x] Planer mit Modell (mit echten Modellen noch nicht erprobt)
7. [x] `scripts/mitspielen.py`, Anmeldung mit Konto aus dem Tag `altes-projekt`
8. [x] `mc.kai.gg`: ansehen, Backup, 1.21.1, neue Welt

## Worauf beim Prüfen zu achten ist

- Der Körper ist weg oder nicht im Spiel: Der Auftrag bleibt liegen und geht weiter, die Oberfläche sagt es.
- Das Gehirn startet neu, während ein Auftrag läuft: Er wird neu gemessen, nicht als fertig geführt.
- Ein alter Befehl meldet sich nach einem neuen: Seine Meldung zählt nicht.
- Ein Unbefugter schreibt „stopp“ oder HTML in den Chat: nichts passiert.
- Der Bot stirbt beim Sammeln: Der Bestand sinkt, der Haken bleibt aus.
