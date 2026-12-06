# Fortschritt

Stand: 2026-12-06 19:59 · 4/9 Szenarien bestanden

| Szenario | Ziel | Status | Letzter Lauf | Ergebnis |
|---|---|---|---|---|
| `wood-to-sword` | Ohne Hilfsmittel 6 Stämme abbauen und daraus ein Holzschwert craften. | bestanden | 2026-12-06 04:47:55 | alle Prüfungen grün (4 Läufe) |
| `wooden-pickaxe-stone` | Holzspitzhacke craften und damit 5 Bruchstein abbauen (Werkzeugpflicht verstehen). | bestanden | 2026-12-06 04:50:27 | alle Prüfungen grün (5 Läufe) |
| `shelter-night` | Eine 3×3-Hütte mit Wänden und Dach bauen und die Nacht darin überleben. | bestanden | 2026-12-06 18:12:20 | alle Prüfungen grün (20 Läufe) |
| `kill-zombie-drops` | Einen Zombie im Nahkampf besiegen und den Drop einsammeln. | bestanden | 2026-12-06 18:56:35 | alle Prüfungen grün (15 Läufe) |
| `torch-light` | Kohle abbauen und daraus 4 Fackeln craften und setzen. | offen | – | noch nie gelaufen |
| `furnace-smelt` | Ofen craften, Erz abbauen und zu Barren schmelzen. | offen | – | noch nie gelaufen |
| `bow-from-spider` | Spinnen töten, Faden sammeln und daraus einen Bogen craften. | offen | – | noch nie gelaufen |
| `fish-with-rod` | Angelrute craften und einen Fisch fangen. | offen | – | noch nie gelaufen |
| `farm-wheat` | Feldfrüchte ernten, Samen pflanzen und Weizen ernten. | offen | – | noch nie gelaufen |

## Letzte Läufe

- 2026-12-06 18:56:35 · `kill-zombie-drops` · PASS · drops✓
- 2026-12-06 18:46:32 · `kill-zombie-drops` · FAIL · drops✗
- 2026-12-06 18:40:47 · `kill-zombie-drops` · FAIL · drops✗
- 2026-12-06 18:12:20 · `shelter-night` · PASS · alive✓, shelter✓
- 2026-12-06 18:09:57 · `shelter-night` · FAIL · alive✓, shelter✗
- 2026-12-06 18:07:42 · `shelter-night` · FAIL · alive✓, shelter✗
- 2026-12-06 17:59:36 · `shelter-night` · FAIL · alive✓, shelter✗
- 2026-12-06 17:20:59 · `kill-zombie-drops` · FAIL · drops✗
- 2026-12-06 15:55:54 · `kill-zombie-drops` · FAIL · drops✗
- 2026-12-06 14:27:46 · `kill-zombie-drops` · FAIL · drops✗

## 2026-12-06 · Connector-Prototyp (unmodifizierte Server)

- Echter 26.3-Client joint headless (Xvfb, llvmpipe): `list` → `AIBrain, headlessbot`.
- Client-Mod mit HTTP-API + A*-Pathfinder gebaut (`connector/mod`).
- A*: 14 Blöcke in ~4 s (`path 20`, `arrived at 215,101,215`).
- Abbau verifiziert: Stein `216,100,215` → `minecraft:air`; RCON-Gegenprobe `Successfully filled 1 block(s)`.
- LLM-Agent (`scripts/connector_agent.py`) steuert den Client: zwei Aufgaben
  (nah/fern) mit `--verify` → beide `PASS`.
- Protokoll-Bot endgültig ausgeschlossen (mineflayer/minecraft-protocol kennen
  Protokoll 777 nicht); ViaVersion-Brücke getestet und abgelehnt.
