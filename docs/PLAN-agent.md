# PLAN — Agent, der sich wie ein echter Spieler verhält

Ziel: Aufgaben wie „hole 5 Stein", „baue ein Haus" werden **kleinteilig, effizient
und belegt** abgearbeitet — auf einem fremden Server, ohne Server-Mod.

## Leitprinzipien

1. **Ein echter Spieler denkt in Zielen, nicht in Einzelbefehlen.** „Stein" heißt:
   Werkzeug? Nein → Holz suchen → Pickaxe craften → graben. Der Plan wird aus
   Rezepten und Voraussetzungen abgeleitet, nicht hartkodiert.
2. **Alles Determinismus, was deterministisch sein kann.** Ausführung = fester
   Plan aus Primitiven (laufen, graben, craften, platzieren, angreifen). Das LLM
   darf nur den Plan vorschlagen, nie die Ausführung steuern.
3. **Jeder Schritt hat einen Test.** Ein Meilenstein gilt erst als fertig, wenn
   ein E2E-Lauf auf mc.kai.gg den Beweis liefert (Inventar/Serverchat).
4. **Sicherheit vor Tempo.** Kein Graben unter sich, kein Stehen in Fallschacht,
   Abbruch bei Leben < 6, Flucht vor Mobs.

## Meilensteine

| # | Meilenstein | Beweis (E2E) |
|---|---|---|
| M1 | Job-Engine für Sammeln (Client-Tick) | 64 Sand < 2 min ✅ (90 s) |
| M2 | Wahrnehmung: Blöcke in Reichweite, Expansion bei Nichtfund | „finde Holz" aus Wüste → Wald erreicht |
| M3 | Crafting 2×2 (Planks, Sticks, Table) + 3×3 (Pickaxe) | Inventar: wooden_pickaxe, Serverchat |
| M4 | Werkzeugkette: Stein ohne Pickaxe → Holz → Pickaxe → Stein | „hole 5 Stein" erfolgreich |
| M5 | Mob-Abwehr: bei Angriff fliehen, zurückschlagen, weglaufen bei < 6 HP | Zombie-Test: kein Tod, Aufgabe läuft weiter |
| M6 | Platzieren/Bauen: Wand aus Blöcken nach Plan | 3×3-Hütte mit Tür |
| M7 | Aufgabenplaner (Python) für „baue ein Haus": Fundament → Wände → Dach | Haus steht, Aufgabe meldet fertig |
| M8 | Robustheit: Reconnect, Kick, Tod, Inventarverlust | Chaos-Test 30 min ohne Hänger |

## Architektur

```
Web-Konsole / Chat
      │  Aufgabe ("hole 5 stein")
      ▼
scripts/planner.py         Rezepte + Voraussetzungen → Schrittliste
      │  Schritte: craft(wooden_pickaxe), mine(stone,5)
      ▼
scripts/connector_agent.py führt Schritte aus, prüft nach jedem Schritt
      │  HTTP
      ▼
Client-Mod (ConnectorClient.java)
  /job (mine/find/attack/digdown)   ← Entscheidungen im Tick
  /craft (2×2 / 3×3), /use, /place
  /state /inventory /scan /chat
```

## Baritone & Co. — was wir übernehmen

- **Baritone** (LGPL-3.0, letzter Release 1.20.0; kein 26.4-Build): Ideen und
  ggf. Code für `MineProcess` (Zielwahl), `ToolSet` (Werkzeugwahl),
  `PathingBehavior` (A* mit Sprüngen). Port nur für die Teile, die wir brauchen.
- **Impact** (nicht quelloffen, kommerziell) → nur als Verhaltensreferenz.
- **Meteor Client** (GPL-3.0, aktiv) → Pathing-/KillAura-Verhalten ansehen.

## PO-Notizen (Was Baritone besser macht — und wir noch nicht)

- **Absturz-Schutz**: Baritone bewertet Fallhöhe, Lava, Wasser, Feuer als Kosten und
  plant Treppen/Umwege. Unser `/move` lief geradeaus in eine Schlucht — jetzt
  stoppt wenigstens der Hazard-Check vor Abgrund/Wasser/Lava. A* braucht dieselbe
  Bewertung (TODO H1).
- **Feststecken**: Baritone gräbt sich frei oder baut hoch. Wir brechen nur ab (TODO H2).
- **Nachts/Untote**: Baritone hat kein Kampfsystem; das ist unsere eigene Aufgabe (M5).
- **Konsequenz für mich als PO**: jede neue Bewegung/Aktion braucht vorher die Frage
  „Was macht ein echter Spieler hier nicht?" — Hazard-Test im E2E, nicht nur Erfolg.

## Nächste konkrete Schritte (Arbeitsliste)

1. [ ] `/find` Job: Blocktyp suchen, Radius erweitern, Richtung halten.
2. [ ] `/craft`: 2×2 im Inventar, 3×3 am Tisch (Klick-Sequenzen, deterministisch).
3. [ ] `/use`: Rechtsklick auf Block (Tisch öffnen).
4. [ ] Planner: Rezeptgraph + „was fehlt mir"-Kette.
5. [ ] `/attack`: nächster Hostile in 6 Blöcken, anschlagen; Flucht bei < 6 HP.
6. [ ] `/digdown`: Treppe 1×2 nach unten bis Zielstein, ohne Sand über sich.
7. [ ] Hausbau: Bauplan als Blockliste, Platzieren mit Bestand prüfen.
8. [ ] Nacht-Cron: E2E-Suite + offene Punkte abarbeiten, morgens Report.
9. [ ] H1: A*-Kosten für Fall/Lava/Wasser; Test: Bot läuft nicht in Schlucht.
10. [ ] H2: Feststecken → freigraben/hochbauen statt abbrechen.
11. [ ] H3: Fallschaden vermeiden (max. 3 Blöcke), Wasser als Weg erlauben.
