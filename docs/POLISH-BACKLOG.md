# POLISH-BACKLOG — Politur (gegen Ende der Roadmap)

Wunsch des PO (11.12.): irgendwann sollen die **Bewegungen flüssig** aussehen und der
Bot soll **Abbau-Animationen wirklich senden** — kein Zucken, kein schwebender Abbau.
Bewusst **nicht jetzt**: erst müssen Bauen, Farmen und Portal stehen (BAUKASTEN), sonst
poliert man eine Baustelle.

**Warum das später billiger ist:** Politur arbeitet an derselben Tick-Schleife wie die
Bewegung. Solange Pfade, Sprünge und Grab-Budget noch täglich umgebaut werden, würde
jede Glättung beim nächsten Umbau wieder herausfallen. Erst wenn die Aufgaben stabil
laufen, ist die Bewegung selbst das Ziel.

**Ehrliche Grenze:** Der Client spielt einen echten Account — alles, was er tut, geht als
Paket an den Server. „Animation senden" heißt also nicht nur lokal zeichnen, sondern die
Pakete schicken, die ein menschlicher Client schickt. Was der Server nicht bekommt, sieht
kein anderer Spieler.

## Regeln für alle Politur-Punkte

1. **Sichtbar für andere** — Beweis ist ein zweiter Client (Zuschauer) oder ein
   Paket-Mitschnitt, nicht die eigene Wahrnehmung im Log.
2. **Messbar** — jede Bewegung hat eine Zahl (max. Δ pro Tick, Winkelgeschwindigkeit,
   Anteil der Ticks mit Bewegung), sonst ist „fühlt sich besser an" keine Abnahme.
3. **Nichts verschlechtern** — Pfadfindung und Aufgaben dürfen nicht langsamer werden.
   Vorher/nachher dieselbe Aufgabe mit Zeitvergleich.
4. **Keine Cheats** — Glättung darf keine Reichweite, kein Fliegen, kein Durchgehen
   durch Blöcke erzeugen. Die bestehenden Guards (`DigGuard`, Reichweite) bleiben.

## Punkte

| ID | Was | Fertig, wenn … | Technischer Ansatz (prüfen, nicht raten) |
|---|---|---|---|
| **POL-1** | **Flüssige Bewegung statt Sprung** | Positions-Abtastung mit 20 Hz zeigt höchstens 0,25 Block pro Tick und keine Richtungswechsel über 45° in einem Tick; dieselbe Aufgabe (10 Sand) dauert nicht länger als jetzt | Zielgeschwindigkeit aus dem Pfad ableiten, Beschleunigung/Bremsung über mehrere Ticks, `setDeltaMovement` statt Positions-Setzen; Pfadwechsel als Kurve, nicht als Ecke |
| **POL-2** | **Abbau-Animation senden** | Ein zweiter Client sieht Arm-Schwung und Riss-Textur am Block; im Mitschnitt stehen `START_DESTROY_BLOCK`/`STOP_DESTROY_BLOCK` | `player.swing(InteractionHand.MAIN_HAND)` je Schlag; Abbau über `client.gameMode.startDestroyBlock/continueDestroyBlock` (sendet Aktionspakete und lässt die Riss-Overlays laufen) statt Blöcke still zu entfernen |
| **POL-3** | **Blickführung** | Kopfdrehung max. ~15°/Tick, Blick ist vor dem Laufen am Ziel, kein Zucken bei Richtungswechseln | Yaw/Pitch auf Zielwinkel interpolieren, kurze Totzone, Priorität: Blick vor Bewegung |
| **POL-4** | **Gehen wie ein Spieler** | Kein Sprint in Innenräumen, Sprung nur bei Stufe >0,5 Block, Sneaken an Kanten >3 Blöcke | Sprint/Sneak als Flags aus dem Pfadkontext, Sprungentscheidung an der Kante statt pauschal |
| **POL-5** | **Werkzeug- und Hotbar-Wechsel sichtbar** | Ein Zuschauer sieht den Wechsel; zwischen Wechsel und erstem Schlag liegt mindestens ein Tick | Slot-Wechsel als eigene Aktion mit Verzögerung, nicht im selben Tick wie der Schlag |
| **POL-6** | **Setzen von Blöcken mit Handbewegung** | Platzierung löst Schwung und Sound aus; `place`-Paket und Schwung gehören zusammen | `swing` nach erfolgreichem Platzieren, Blick vor dem Setzen ausrichten |
| **POL-7** | **Nicht einfrieren** | In Wartezeiten bleibt der Bot lebendig (Blickbewegung, Atem-Pause), ohne die Aufgabe zu verzögern | Idle-Animation nur bei `idle`, hart abgeschaltet, sobald ein Task läuft |
| **POL-8** | **Essen, Schlafen, Türen wie ein Mensch** | Essen mit Halte-Zeit, Tür öffnen/schließen mit Verzögerung, keine Teleport-Türen | `useItem`-Tickfolge statt Ein-Tick-Aktion; Tür als zweiseitige Aktion |

## Abnahme-Idee (ein Skript, kein Gefühl)

`scripts/motion_check.py` (noch nicht gebaut): liest `/state` mit 20 Hz für 30 s während
einer festen Aufgabe und schreibt Kennzahlen — max. ΔPosition/Tick, Verteilung der
Winkelsprünge, Anteil Ticks ohne Bewegung, Anzahl `swing`-Ereignisse. Damit ist POL-1
und POL-3 vorher/nachher vergleichbar, und ein Rückschritt fällt auf.

## Reihenfolge, wenn es so weit ist

POL-2 (Abbau-Animation) → POL-3 (Blick) → POL-1 (Bewegung) → POL-5/POL-6 (Hände)
→ POL-4 (Gehen) → POL-7/POL-8 (Leben). Grund: die Animation ist eine kleine,
abgeschlossene Änderung mit sofort sichtbarem Ergebnis; die Bewegungsglättung greift
am tiefsten in die Tick-Schleife ein und sollte zuletzt kommen.
