# EPIC — Enderdrache besiegen (ohne Cheats)

Ziel: Der Agent tötet den Enderdrachen in einem echten Survival-Lauf. Keine
`/give`, `/setblock`, `/fill`, kein Kreativmodus. Erlaubt bleibt Admin-Infrastruktur
(`tp` zum Zurücksetzen nach Tod, `difficulty`, `time`, `setworldspawn`).

## Phasen mit Beweis

| # | Phase | Beweis |
|---|---|---|
| E1 | Nether-Portal bauen und anzünden | RCON: 10× `obsidian` im Rahmen, `nether_portal` aktiv |
| E2 | Nether betreten, Festung finden | Client-Dimension `the_nether`, Position; Festung per `/locate structure` (Recherche) bzw. Erkundung |
| E3 | Blaze Rods (2+) und Enderperlen (12+) | Inventar: `blaze_rod`, `ender_pearl` |
| E4 | 12× `ender_eye` craften | Inventar |
| E5 | Stronghold finden (Enderauge werfen, graben) | RCON: `end_portal_frame` gefunden, Augen eingesetzt |
| E6 | End betreten, Kristalle zerstören | Dimension `the_end`; 0 `end_crystal` |
| E7 | Drache besiegen | Serverchat „Dragon defeated", `dragon_egg`/XP |

## Was der Client dafür noch können muss

1. **Dimensionen**: Portal betreten (stehen bleiben, warten), Dimension im `/state` melden.
2. **Essen/Heilung**: `useItem` mit Nahrung, HP-Regeneration abwarten.
3. **Bogen**: ziehen (useItem, 20 Ticks), loslassen, Pfeile prüfen.
4. **Kampf 2.0**: Zielwahl (Kristalle vor Drache), Ausweichen vor Atem, Wasser-Eimer,
   Blöcke als Schutz, Rückzug bei HP < 8.
5. **Nether-Navigation**: Lava als tödlich behandeln (schon geblockt), Brücken bauen.
6. **End-Navigation**: Inseln, Void = Abbruch, keine Sprünge ins Leere.

## Stand E1 (13.12. 15:55)
- Feuerzeug steht: `flint_and_steel: 1` im Inventar (RCON 14:23, 15:52 erneut gelesen).
- Portal-Schacht: `portal_dig.py` hat **163 von 242** Planzellen gegraben; RCON-Plan-Probe meldet
  **168 Luft / 74 fest / 0 Fluid** (Start des Laufs: 98 Luft). Bot steht auf `647.30/-53.00/-493.45`,
  Schacht damit bei y-53; Ziel-Standzelle `642/-54/-492` noch 74 Zellen weg.
- Werkzeug: 2× `stone_pickaxe` (Schaden 107/112) + 2× `wooden_pickaxe` (Schaden 0/0) = **161 Hiebe**
  für 74 Zellen — kein Engpass mehr (der Cobble-Craft läuft wieder, F-132 nicht reproduzierbar).
- Offen: 74 Zellen; erster Block ist `649/-54/-492` (Standzelle fehlte, F-136 gefixt, noch nicht live gelaufen).
- Danach Obsidian-Rahmen. Obsidian ist **nicht abbaubar** (nur Diamant/Netherit) und im 48er-Radius nicht
  vorhanden — der Rahmen muss gegossen werden (F-043/F-050/F-051: Quellen-Zensus, Guss-Mechanik F-045/F-046 belegt).

## Reihenfolge (der Nachtbau arbeitet von oben nach unten)
1. E1 fertigstellen (Flint → Feuerzeug → Obsidian → Rahmen → anzünden)
2. E2–E3: Nether, Festung, Blaze, Endermen
3. E4–E5: Augen, Stronghold
4. E6–E7: End, Kampf

## Harte Regeln
- Ein Server (mc.kai.gg), ein Client (`aibrain-client.service`). Keine lokalen Server.
- Kein Pixel-/GUI-Klicken; alles über die Mod-API.
- Jede Phase: RCON-/Inventar-Beweis, Commit, Häkchen hier.
