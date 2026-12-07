# OPS-7 · Repo-Historie verkleinern (alte Server-Jars, `git filter-repo`) – bewusst optional

| Feld | Wert |
|---|---|
| **Epic** | OPS – Labor, Tests und Betrieb |
| **Priorität** | P2 (optional; nur nach ausdrücklicher Zustimmung des Projektinhabers und aller Clone-Besitzer) |
| **Horizont** | H2 (sinnvoll vor einem ersten öffentlichen Release, OPS-3) |
| **Aufwand** | S (≤ ½ Tag) Durchführung + Koordination aller Clones; Teil 0 (Passwort-Rotation) S und **nicht** optional |
| **Abhängig von** | OPS-6 (Cron muss pausierbar sein und sauber neu klonen); sollte vor OPS-5 (Datensätze verweisen auf Commits) und vor OPS-3 (Release-Tags) entschieden werden |
| **Quelle** | HANDOVER §5 „Repo-Größe" (Befehl `git filter-repo --path testserver-survival --path survivalserver --invert-paths`), Commits `4793582` „untrack bundled server jar", `792aee1` „untrack server runtime files", `fdf1dce` |
| **Status** | offen |

## User Story
Als neuer Mitwirkender möchte ich das Repo in Sekunden statt in Minuten klonen, ohne 127 MB alte Server-Jars mitzuladen; als Projektinhaber möchte ich dabei keine Belege, Commit-Verweise oder laufenden Automationen verlieren.

## Ausgangslage (Ist-Zustand)
Gemessen am 2026-12-07 auf dem Mac-Clone:
- `git count-objects -vH`: `size-pack: 127.74 MiB`; `du -sh .git` = 132 MB; 114 Commits; Branches `main`, `mac-docker-setup` (lokal und `origin`).
- Größte Blobs (`git rev-list --objects --all | git cat-file --batch-check`):
  - `testserver-survival/server.jar` 62,3 MB (HANDOVER nennt 26 MB – das ist die andere Jar)
  - `survivalserver/versions/26.3/server-26.3.jar` 26,7 MB
  - `survivalserver/libraries/it/unimi/dsi/fastutil/8.5.18/fastutil-8.5.18.jar` 24,0 MB
  - danach nur Bibliotheken ≤ 3 MB unter `survivalserver/libraries/…`
- Speicher je Top-Level-Pfad in der Historie (komprimiert): `survivalserver` 67,0 MB, `testserver-survival` 60,0 MB, `docs` 0,8 MB, alles andere < 0,5 MB. **Rund 99 % des Repos sind die beiden Server-Verzeichnisse.**
- Seit `fdf1dce` sind `testserver*/` und `survivalserver/` nicht mehr getrackt (`.gitignore`), die Blobs liegen nur noch in alten Commits.
- **Sicherheitsbefund:** In der Historie liegen `testserver-survival/server.properties` (14 Versionen) und `survivalserver/server.properties` mit gesetztem `rcon.password=` (Wert hier bewusst nicht wiedergegeben), dazu `ops.json`, `whitelist.json`, `config/aibrain.json` (ohne API-Key). Das Repo ist **öffentlich** (`gh repo view`: `PUBLIC`, 0 Forks, 0 Sterne). Ein Umschreiben der Historie macht ein veröffentlichtes Passwort nicht wieder geheim.
- **Commit-Verweise, die ein Umschreiben brechen würde:** LEARNINGS nennt u. a. `819b385`, `4d51844`, `194445f`, `1e04ec9`, `ed8f59a`; HANDOVER `33e0b9a`, `fdf1dce`; `state/runs.jsonl` enthält `"commit": "89d4947"`; GitHub-Actions-Läufe und Merge-Nachrichten verweisen auf SHAs.
- **Clones:** Mac (Entwicklung), Linux-Rechner (Hermes-Cron `cbe2160c3223`, pusht stündlich), Produktionsserver `152.53.237.118:/home/server/aibrain` (ob dort ein Git-Clone liegt (?)).

## Ziel (Soll-Zustand)
- **Teil 0 (Pflicht, unabhängig von der Entscheidung):** Das historisch veröffentlichte RCON-Passwort wird nirgends mehr verwendet.
- **Teil 1 (optional):** Entweder bleibt die Historie unverändert und neue Mitwirkende klonen mit Filter (Option A), oder die Historie wird einmalig umgeschrieben (Option B), sodass ein frischer Clone < 5 MB groß ist, alle Commit-Verweise im Repo auf neue SHAs zeigen und alle Clones neu aufgesetzt sind.

## Umsetzung
### Teil 0 – Passwort-Rotation (Pflicht)
1. Auf jedem Rechner mit Testserver das RCON-Passwort ändern: `testserver-survival/server.properties` → `rcon.password=<neu>`, Docker: `.env` → `AIBRAIN_RCON_PASSWORD=<neu>`, dann Server neu starten. Neues Passwort nur in gitignored Dateien.
2. Prüfen, dass RCON nur lokal erreichbar ist: Docker bindet `127.0.0.1:25576` (siehe `docker-compose.yml`); Linux-Server: `ss -ltnp | grep 25576` muss `127.0.0.1` oder Firewall-Schutz zeigen (?). Falls öffentlich gebunden: `rcon.ip`/Firewall anpassen.
3. Web-Konsole (`AIBRAIN_RCON_PASSWORD` in `web/.env` auf dem Produktionsserver) auf das neue Passwort umstellen, falls sie denselben Server anspricht (?).
4. Beleg: altes Passwort per `python3 scripts/rcon.py` mit überschriebenem `AIBRAIN_RCON_PASSWORD` → Authentifizierungsfehler; neues → `list` antwortet.

### Teil 1, Option A – Historie behalten, Clone verschlanken (empfohlen)
5. HANDOVER §4 Schnellstart ändern auf
   `git clone --filter=blob:limit=1m https://github.com/kaiffeetasse/aibrain-minecraft.git`
   (Partial Clone: große Blobs werden nur bei Bedarf nachgeladen, z. B. bei `git checkout` alter Commits). Alternativ für reine Leser `--depth 50`.
6. HANDOVER §5 „Repo-Größe" ersetzen: Messwerte oben, Hinweis auf Partial Clone, Verweis auf diese Story für das Umschreiben.
7. Kein Force-Push, keine SHA-Änderung.

### Teil 1, Option B – Historie umschreiben (nur nach Freigabe)
8. **Vorbereitung (Tag X − 1):**
   - Zustimmung schriftlich (Issue/Chat) vom Inhaber; Liste aller Clones und offenen Branches (`git branch -a`, `gh pr list`).
   - Backup: `git clone --mirror https://github.com/kaiffeetasse/aibrain-minecraft.git aibrain-backup.git` und als Tarball außerhalb des Repos sichern.
   - Alle Arbeit pushen bzw. als Patch sichern (`git format-patch origin/main..mac-docker-setup`).
   - Hermes-Cron pausieren (Job `cbe2160c3223` deaktivieren); Lab-Lock (OPS-6) halten, damit nichts mehr committet.
9. **Umschreiben in einem frischen Mirror-Clone** (nie im Arbeits-Clone):
   ```bash
   pip install git-filter-repo        # oder brew install git-filter-repo
   git clone --mirror https://github.com/kaiffeetasse/aibrain-minecraft.git work.git
   cd work.git
   git filter-repo --path testserver-survival --path survivalserver --path testserver --invert-paths
   # Zusätzlich Sicherheitsnetz für versehentlich getrackte Jars an anderen Orten:
   git filter-repo --strip-blobs-bigger-than 5M --force
   ```
   `git filter-repo` schreibt `filter-repo/commit-map` (alte → neue SHA). Diese Datei sichern.
10. **SHA-Verweise im Inhalt nachziehen:** Skript `scripts/remap_shas.py <commit-map>` (einmalig, danach löschen oder unter `scripts/oneoff/` ablegen): ersetzt in `docs/**/*.md`, `state/runs.jsonl` (Feld `commit`) und `docs/superpowers/plans/*.md` jede 7- bis 40-stellige Hex-Folge, die als Präfix eines alten SHA eindeutig ist, durch das gleich lange Präfix des neuen SHA. Ergebnis als normaler Commit auf dem umgeschriebenen `main`: `docs: remap commit ids after history rewrite`. Ein Abschnitt in `docs/LEARNINGS.md` nennt Datum, Grund und Ablageort der `commit-map`.
11. **Kontrolle vor dem Push:** `git count-objects -vH` (Ziel `size-pack` < 5 MiB); `git log --all -- 'testserver-survival/*' 'survivalserver/*'` leer; `./gradlew build test` im Checkout grün; `python3 scripts/lab.py --status` erzeugt dieselbe Tabelle wie vorher (bis auf SHAs).
12. **Push:** `git push --force --mirror origin` (überschreibt alle Branches und Tags). Danach in GitHub prüfen, ob `refs/pull/*` alte Objekte festhalten; für endgültiges Entfernen ggf. GitHub-Support um `gc` bitten (?).
13. **Clones neu aufsetzen** (jede Maschine): gitignored Laufzeit (`testserver-survival/`, `docker/mc-data/`, `connector/` Laufzeitdateien, `.local/`, `.env`) bleibt im alten Ordner; neuer Clone daneben, gitignored Ordner hinüberverschieben, alten Ordner nach Prüfung löschen. Nie `git pull` auf einem alten Clone (würde die alte Historie wieder einmischen und beim nächsten Push zurückbringen).
14. Cron wieder aktivieren; erster Lauf muss `sync_repo.sh` mit Exit 0 und einen neuen Datensatz liefern.

## Akzeptanzkriterien
- [ ] AC1 (Teil 0) RCON mit dem historischen Passwort scheitert auf allen Testservern; mit dem neuen antwortet `list`. Kein neues Passwort in getrackten Dateien (`git grep -n "rcon.password="` leer).
- [ ] AC2 (Option A) `git clone --filter=blob:limit=1m …` in einen leeren Ordner: `du -sh .git` < 10 MB (?), `./gradlew build` grün.
- [ ] AC3 (Option B) Frischer normaler Clone: `git count-objects -vH` → `size-pack` < 5 MiB; `git rev-list --objects --all | git cat-file --batch-check='%(objectsize)' | sort -n | tail -1` < 5 MB.
- [ ] AC4 (Option B) Jeder in `docs/**/*.md` und `state/runs.jsonl` genannte SHA (Regex `\b[0-9a-f]{7,40}\b` mit Kontext „commit"/Backticks) löst sich mit `git cat-file -e <sha>^{commit}` auf.
- [ ] AC5 (Option B) `./gradlew build test` und `./gradlew -p connector/mod build test` grün; CI auf dem umgeschriebenen `main` grün.
- [ ] AC6 (Option B) Nach dem Wiederanlauf schreibt der Cron einen Datensatz; `git log origin/main --oneline | wc -l` ≥ 114 + neue Commits (keine verlorenen Commits).
- [ ] AC7 (Option B) Das Backup `aibrain-backup.git` existiert außerhalb des Repos und `git -C aibrain-backup.git log --oneline | wc -l` = Commit-Zahl vor dem Umschreiben.

## Testplan
- **Unit:** `scripts/test_remap_shas.py` (nur Option B) – Präfix-Ersetzung mit kleiner Fake-`commit-map`: eindeutige Präfixe ersetzt, mehrdeutige unverändert und gemeldet, Nicht-SHA-Hexwerte (z. B. Farbcodes, UUID-Teile in `LEARNINGS`) unverändert.
- **Live:** Generalprobe vollständig auf einem privaten Test-Repo (Mirror-Push nach `kaiffeetasse/aibrain-minecraft-rewrite-test` (?)): Schritte 9–13 durchspielen, AC3–AC5 messen, Test-Repo löschen. Erst dann echter Durchlauf.

## Alternativen und Was-wäre-wenn
| Option | Vorteile | Nachteile | Wann wählen |
|---|---|---|---|
| A Historie behalten, Partial Clone dokumentieren (empfohlen) | Kein Risiko, keine SHA-Brüche, kein Koordinationsaufwand; Alt-Commits bleiben prüfbar | Server-Speicher bleibt 128 MB; `--mirror`-Clones (Backups, Cron) bleiben groß | Solange 128 MB niemanden ernsthaft stören |
| B `git filter-repo` auf die Server-Verzeichnisse (+ `--strip-blobs-bigger-than`) | Repo < 5 MB, saubere öffentliche Historie | Alle SHAs ändern sich; Force-Push; alle Clones neu; Doku-Verweise nachziehen; Cron-Pause | Vor einem öffentlichen Release, wenn Clone-Größe Mitwirkende abschreckt |
| C Neues Repo mit einem Start-Commit, altes archivieren | Einfachste Durchführung, kleinstes Repo | Gesamte Historie und alle Belege in Commits nur noch im Archiv | Nur bei Neuanfang (z. B. Umbenennung auf „Blockmate") |
| D Git LFS nachträglich (`git lfs migrate import`) | Große Dateien aus normalem Git raus | Schreibt ebenfalls Historie um; LFS-Kontingent; die Jars werden gar nicht mehr gebraucht | Nicht empfohlen |

**Was wäre, wenn …**
- … ein alter Clone nach dem Force-Push doch `git pull` macht und pusht → die alte Historie kommt zurück. Gegenmittel: vor dem Push in Schritt 12 Branch-Schutz „no force push" erst nach dem Umschreiben aktivieren und „require linear history"; zusätzlich prüft `scripts/sync_repo.sh` nach dem Pull, ob `git merge-base --is-ancestor <neuer Root-Commit> HEAD` gilt, sonst Exit 1 mit „alter Clone – neu klonen".
- … der Cron während des Umschreibens weiterläuft und pusht → sein Push wird abgelehnt (non-fast-forward) oder überschrieben; deshalb Cron in Schritt 8 pausieren und nach Schritt 14 zuerst `sync_repo.sh` prüfen.
- … `remap_shas.py` einen Verweis falsch ersetzt (Hex-Zufallstreffer) → nur eindeutige Präfixe ersetzen, Diff vor dem Commit lesen; Fehler sind reine Doku-Fehler und per Folge-Commit korrigierbar; die `commit-map` bleibt als Nachschlagewerk.
- … ein noch nicht gemergter Branch (`mac-docker-setup` oder später neue) existiert → er wird beim `--mirror`-Umschreiben mit umgeschrieben; lokale, ungepushte Commits müssen vorher gepusht oder als Patch gesichert (Schritt 8) und danach auf dem neuen Stand mit `git am` eingespielt werden.
- … sich herausstellt, dass in der Historie doch ein API-Key liegt → Key sofort beim Anbieter widerrufen (unabhängig von dieser Story); Umschreiben allein genügt bei einem öffentlichen Repo nie.

## Risiken und offene Fragen
- **Entscheidung des Inhabers:** Option A (nichts umschreiben) oder B? Diese Story empfiehlt A, bis ein konkreter Anlass (öffentliches Release, Beschwerden über Clone-Zeit) besteht.
- Teil 0 ist unabhängig davon sofort nötig: Wird das alte RCON-Passwort noch irgendwo verwendet, und war der RCON-Port des Linux-Testservers je öffentlich erreichbar (?)
- Liegt auf dem Produktionsserver ein Git-Clone, der bei Option B neu aufgesetzt werden muss (?)
- Verweise außerhalb des Repos (Chatverläufe, Hermes-Job-Prompt, Notizen) auf alte SHAs werden nicht umgeschrieben.

## Definition of Done
Siehe `docs/TODO.md` (Build grün, Live-Test belegt, Lauf protokolliert, LEARNINGS/CAPABILITIES/KNOWN_ISSUES aktualisiert).
