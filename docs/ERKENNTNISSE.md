# Was wir aus dem alten Projekt gelernt haben

Vom 6. bis 15. Dezember 2026 lief hier ein eigener Bot: eigener Server-Mod, eigener Client, Python-Werkzeuge,
stündliche Agenten. Er ist durch [AltoClef im Ordner `body/`](../body/README.md) ersetzt. Das hier ist, was bleibt.
Der alte Stand ist als Tag gesichert, siehe [unten](#wo-der-alte-code-liegt).

## Warum wir neu angefangen haben

- Nach neun Tagen schaffte der eigene Bot 9 bis 10 von 13 Grundaufgaben. AltoClef kam im zweiten Versuch bis ins End.
- Ein LLM, das jeden Schritt einzeln steuert, ist zu teuer und zu langsam. Es soll planen, nicht laufen.
- Viel Arbeit ging in eine einzige Welt: Koordinaten, Stollen, Portalpläne. Nichts davon half in der nächsten.

## Prüfen

| Regel | Was passiert ist |
|---|---|
| **Nur der Server zählt als Beweis** | Der Agent meldete „Unterschlupf gebaut und geprüft“. Es stand keiner, seine Proben hatten gewachsenen Fels getroffen |
| **Zuwachs messen, nicht Bestand** | Ein Test bestand ohne jede Handlung, weil Holz und Schwert schon im Inventar lagen |
| **Jede Messung braucht eine Gegenprobe** | „783 von 783 fest“ für ein Gebiet mit einer bekannten Höhle: Das Messgerät war blind |
| **Keine Antwort ist kein Nein** | Nicht geladene Gebiete und leere Antworten wurden als „da ist nichts“ gelesen |
| **Auf Familien prüfen** | Gefordert war Eichenholz, die Welt war ein Fichtenwald. Geprüft werden Endungen wie `_log` |
| **Das Ergebnis prüfen, nicht die Form** | Ein Erdloch bestand als „Hütte“: Dach zu, Wände zu. Gebaut war nichts |
| **Kann der Test überhaupt bestehen?** | Kampftests liefen auf `peaceful`. Dort erscheint kein Monster |
| **Auf `peaceful` tut nichts weh** | Ein Bot sprengte sich neben einem Kristall und hatte danach volle 20 Leben. Auf `easy` waren es 15 |
| **Testwelt immer frisch** | Die alte Testwelt war leer gefällt und ausgehöhlt. Auch die gemerkte Karte des Bots muss weg |
| **Auch die Übergabe beim Empfänger messen** | „5 Erde gebracht“, aber der Spieler hatte 0: zu weit weg und in die falsche Richtung geworfen |
| **Aufbaufehler getrennt zählen** | „Server war weg“ ist kein Fehlschlag des Bots |
| **Zeiten und Belege nie formulieren lassen** | Ein Agent hat Uhrzeiten und einen Commit erfunden. Beides kommt aus Befehlsausgaben |

## Spielen

Rechts steht, welcher Test aus dem [Skilltree](skilltree/ueberleben.md) die Regel absichert.

| Regel | Test |
|---|---|
| Lava und Wasser fließen in jede frisch gegrabene Zelle, auch in die eigene. Offene Seiten sofort zusetzen. Das hat mehrere volle Inventare gekostet | `U4.3` |
| Ein Platz zum Stehen braucht festen Boden. „Luft“ über Lava ist keiner | `U4.1` |
| Aus Wasser mit steilem Ufer kommt der Bot nicht von allein. Uferblöcke abbauen oder aufschütten | `U11.4` |
| Vor dem Graben ausrechnen, wie viele Spitzhacken es braucht. Eine aus Stein hält 131 Blöcke | `U12.3` |
| Obsidian entsteht nur aus Lava**quellen**. Ein Becken mit 25 Lavablöcken hatte genau eine | `E5.1` |
| Beim Gießen mindestens 3 Blöcke Abstand halten, hinter einer Ecke. Vorher die Sichtlinie prüfen, nicht nur die Entfernung | `E5.2` |
| Der nächste Treffer einer Suche ist oft der unerreichbare, etwa unter Stein oder Wasser | `E1.1` |
| Pfeiler in Minen und Wracks sind auch Stämme. Liegen mehr als 3 Blöcke Boden oder Wasser darüber, ist es kein Baum. Im Nether gilt das nicht | `E1.1` |
| Wer sich umdreht und im selben Moment wirft, wirft in die alte Richtung. Erst schauen, ein paar Ticks warten, dann werfen | `B15.3` |
| Der Server wirft Spieler raus, die zu schnell chatten: 20 Punkte je Nachricht, 1 Punkt je Tick zurück, Schluss bei 200 | `B16.2` |
| Nach einem Rauswurf bleibt Minecraft im Menü stehen, und den Grund einer Abweisung schreibt es nicht ins Protokoll. Das Gehirn startet es neu und fragt den Server selbst | `test_spiel.py` |
| Verschwinden Sachen beim Überbringen, kann der Bot auch gestorben sein. Springt sein Ort im selben Moment weit weg, zählt es nicht als geliefert | `test_arbeiter.py` |
| „STOOOPPP“ und „nein, lass das“ sind auch Stopp. Was anhalten soll, darf nie erst ein Modell fragen | `B16.1` |
| Bäume immer ganz fällen, Beute sofort einsammeln | `E1.2` |
| Erde lässt sich nur hacken, wenn darüber Luft ist. Gras und Schnee vorher entfernen | `M4.2` |
| Seit 1.18 erscheinen Monster in der Oberwelt nur bei Blocklicht 0, nicht mehr bis 7. Eine Fackel schützt also 13 Schritte weit, nicht 6. Der erste Fackelplan setzte dreimal so viele wie nötig | `B14.1` |
| Werkbank wiederverwenden. Werkzeug wird benutzt, nicht verbraucht, also einmal einplanen | `E1.3` |
| Ein Haus ist fertig, wenn Boden, Wände, Dach, Tür und Licht stimmen und nichts in der Luft hängt | `B11.3` |
| Baritone setzt keine Türen und Wandfackeln („Missing materials“). Der Körper setzt sie selbst: Die Blickrichtung bestimmt, wohin Tür und Treppe zeigen, die angeklickte Fläche die Hälfte und die Achse von Stämmen | `B11.1` |
| Beim Setzen prüft der Server nur die Reichweite, nicht die Sicht. Steht der Bot selbst im Zielfeld, schlägt es fehl | `B11.2` |
| Vom eigenen Dach findet Baritone mitten im Bau keinen Weg hinunter, Ursache offen. Der Körper läuft zur nächsten Kante und springt | `B11.4` |
| Gerüst nie in Felder des Plans und nie in den Innenraum: Baritone setzt es auf dem nächsten Weg wieder hin oder sperrt sich aus. Am Ende baut der Bot es selbst ab, vom Boden aus | `B11.4` |
| Schutzregeln für Baritone gehören in den Grundzustand des Verhaltens. Nur in den Einstellungen gesetzt, sind sie nach dem ersten `pop()` weg | `B19.2` |
| Fremde Bauten nie abbauen. Was der Bot selbst gebaut hat, muss er nach einem Neustart noch wissen | `B19.1` |
| Gefahr geht vor Arbeit, im selben Moment. Das entscheidet Code im Körper, nie ein Modell im Netz | `U3.1` |

Wissen über Erze, Licht, Baustil, Redstone, Tränke und Farmen: [SPIELWISSEN.md](SPIELWISSEN.md).

## Kosten

Gemessen am 8. Dezember mit `deepseek-chat`:

| Aufgabe | Tokens |
|---|---|
| 10 Holz holen, LLM steuert jeden Schritt | 28.000 |
| 8 Fackeln | 305.000 |
| Steinspitzhacke | 623.000 |
| **10 Stein abbauen, Bot hängt fest, niemand merkt es** | **3.900.000** (0,69 USD, kein einziger Stein) |
| 20 Holz holen, fertiges Programm | **0** |

Daraus folgt:

1. **Erst ohne LLM.** Alles, was sich als Regel schreiben lässt, ist Code.
2. **Fortschritt messen.** Ändern sich Inventar, Ort und Ziel dreimal nicht, wird abgebrochen und gemeldet (`B17.3`).
3. **Höchstens 15 Werkzeuge** für kleine Modelle, sonst wählen sie falsch.
4. **Warten braucht ein eigenes Werkzeug.** Sonst fragt das Modell alle zwei Sekunden, ob der Weizen reif ist.
5. **Budget mit harter Grenze.** Welches Modell wofür, steht in [MODELLE.md](MODELLE.md).

## Agenten, die allein arbeiten

- **Nur einer zur Zeit.** Zwei Läufe auf demselben Rechner stören sich bei Welt, Client und Git.
- **Gezielt stagen**, nie `git add -A`. Das hat einmal 174 Zeilen fremde, halbfertige Arbeit mitgenommen.
- **Nach jedem Pull prüfen.** Ein Merge ohne Konflikt hat `import os` entfernt, danach lief nichts mehr.
- **Protokolle gehören nicht ins Repo.** Sonst ist das Verzeichnis nie sauber und `git pull` bricht ab.
- **Vor einem Neustart die Ursache lesen.** Bei abgelaufener Anmeldung startete ein Wächter den Client alle 13 Minuten neu.
- **Speichergrenze mindestens 2 GB über dem Java-Heap**, sonst beendet das System den Client ohne Meldung.
- **Stündlich ist zu oft.** Sieben Zeitpläne liefen gegen eine gemeinsame Sperre. Besser einmal am Tag gründlich.

## Wo der alte Code liegt

Alles steht im Tag `altes-projekt`. Eine Datei ansehen:

```bash
git show altes-projekt:scripts/bauabnahme.py
```

| Wird gebraucht für | Dort nachsehen |
|---|---|
| Auftragsbuch, Web-Oberfläche (Schritt 4) | `web/src/components/` (Karte, Inventar, Protokoll), `web/src/lib/live-hub.ts` |
| Chat im Spiel (B15 bis B17) | `scripts/chat_agent.py`, `scripts/connector_agent.py` |
| Haus prüfen (B11) | `scripts/bauabnahme.py` mit Tests |
| Anmeldung mit Microsoft-Konto (Schritt 5) | `scripts/mc_token.py`, `scripts/launch_fabric.py` |
| Dienste unter Linux | `ops/`, `deploy/systemd/` |

Die frühere, ausführliche Doku (2.500 Zeilen Einzelbefunde) wurde schon vorher entfernt:
`git show 1c5f745^:docs/LEARNINGS.md`.
