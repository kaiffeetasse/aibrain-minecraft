# Bench 2026-12-14 16:45

**4/13 bestanden**

| Aufgabe | ok | Dauer | Detail |
|---|---|---|---|
| Zustand und Inventar lesen | ✅ | 0.0s | pos=[679.7, 63.4, -477.7] hp=20.0 |
| 3 Sand abbauen | ✅ | 10.6s | 3/3 Sand () |
| 2 Holz abbauen | ❌ | 1.2s | 0/2 Holz (kein Baum) |
| Bretter craften | ❌ | 0.9s | Planks 1->1 (fehlt: minecraft:oak_log) |
| Stöcke craften | ❌ | 0.3s | Sticks 12->12 (fehlt: planks) |
| Werkbank craften | ❌ | 0.3s | Tisch 0->0 (fehlt: planks) |
| 2 Fackeln craften | ❌ | 0.3s | Fackeln 0->0 (fehlt: coal) |
| 2 Weizen pflanzen | ❌ | 0.5s | kein Farmland in der Nähe |
| 2 Brot backen | ❌ | 0.6s | Brot 0->0 (kein Tisch verfügbar) |
| Brot in die Kiste legen | ❌ | 0.1s | nichts zu lagern (kein Brot) |
| Zum Haus laufen | ✅ | 10.0s | Abstand zum Haus 0.9 (am Haus) |
| 3x2-Wand bauen | ❌ | 6.6s | 2/8 Blöcke |
| 2 Blöcke Stollen graben | ✅ | 1.2s | 4 Blöcke gegraben |

> Hinweis (Planer 14.12. 17:05): Ein Zwischenstand 16:53 (`2/2 bestanden`, nur `craft_planks` + `craft_table`)
> war ein Teil-Lauf (`scripts/bench_tasks.py --only` nach Commit 383d7be) und kein voller Bench; er hatte diese
> Datei überschrieben. Maßgeblich ist der letzte **vollständige** Lauf: 2026-12-14 16:45, **4/13**.
