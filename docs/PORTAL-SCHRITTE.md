# PORTAL-SCHRITTE (F-176) — Zerlegung in Einzelaufgaben

Stand 15.12.2026 10:10, Quelle RCON + Skripte im Repo.
**Eine Zeile pro Lauf. Erst weitermachen, wenn die „pruefen"-Zeile *Test passed* liefert.**
Kein /give /setblock /fill, kein Kreativmodus; Belege nur per RCON.

Hinweis Mechanik: **Kein Diamant nötig.** Obsidian wird hier nicht abgebaut, sondern
gegossen: Lava in die Rahmenzelle setzen, Wasser darauf → `obsidian`
(`pour_test.py`: `/bucket/fill` Lava → `/bucket/empty` Rahmenzelle → `/bucket/empty` Wasser).
Nötig sind 1 Eimer (3 Eisen), 1 Feuerzeug (1 Eisen + 1 Flint), Brennstoff zum Schmelzen.

## F-176a — Werkzeug: Steinpickel
- Skript: `python3 scripts/tool_prep.py --dry-run` → dann `--execute` (craftet Holz-/Steinpickel am Tisch).
- pruefen: RCON `data get entity SuperAnii Inventory` enthält `minecraft:stone_pickaxe`.

## F-176b — Schacht freimachen (Grabplan)
- Skript: `python3 scripts/portal_dig.py --dry-run` → `--execute --budget 120`.
- pruefen: `execute if block 641 -54 -493 minecraft:air` = Test passed und
  `python3 scripts/portal_dig.py --dry-run` meldet 242/242.

## F-176c — Eisen holen
- Ziel: 4 `raw_iron` (Cluster 656/-59/-512, Decken-Check F-165) mit Steinpickel; danach
  `minecraft:iron_ore` abbauen bis Inv >= 4. Brennstoff: Kohle oder Planken mitnehmen.
- pruefen: RCON Inventar `minecraft:raw_iron >= 4`.

## F-176d — Schmelzen
- `/smelt` am Ofen 679/64/-492 (Endpoint `/smelt` aus `scripts/toolbox.py`), 4 Roheisen + Brennstoff.
- pruefen: Inventar `minecraft:iron_ingot >= 4`.

## F-176e — Eimer + Feuerzeug craften
- `bucket` = 3 Eisen; `flint_and_steel` = 1 Eisen + 1 Flint (Flint aus Gravel, `/job block=minecraft:gravel`).
- pruefen: Inventar hat `minecraft:bucket` und `minecraft:flint_and_steel`.

## F-176f — Guss in den Rahmen (9 Rahmenzellen)
- Wasserquelle: Beet-Wasser 677/63/-479 (nicht neu anlegen!).
- Skript: `python3 scripts/pour_test.py --dry-run` → `--execute` je Zelle (Reihenfolge aus `pour_plan.py`).
- pruefen: `python3 scripts/portal_frame.py --origin 640 -54 -493 --axis x --width 4 --height 5 --corners`
  meldet 14/14 Obsidian (oder mind. 10 Frame-Zellen ohne Ecken).

## F-176g — Anzünden
- Bot vor den Rahmen stellen, `flint_and_steel` in die Hand (`/hotbar`), `/use` auf die untere
  Innenzelle (641/-53/-493).
- pruefen: RCON `execute if block 641 -53 -493 minecraft:nether_portal` = Test passed.
