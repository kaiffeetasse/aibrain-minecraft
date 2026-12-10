# Mod/RCON-Pfad ist archiviert (PO-Entscheidung 2026-12-10)

## Entscheidung

Ab 2026-12-10 gibt es **einen** Weg: den Client-Agenten (echter Minecraft-Client, kein Mod, kein
RCON). Er funktioniert auf fremden Servern und auf dem eigenen. Der Mod-/RCON-Weg ist stillgelegt.

## Was archiviert ist

- **Git-Tag** `mod-rcon-final` und **Branch** `archive/mod-rcon` enthalten den vollständigen Stand
  (Fabric-Mod, RCON-Konsole, Rollen/Guard, Deploy-Skripte für den Mod-Server).
- Aus der Oberfläche entfernt: `/connect`, `/dashboard`, `/sessions`, `/runs` (leiten auf `/` um),
  RCON-Felder, „Erweitert"-Navigation, interne Server-Adressen.
- Die Startseite hat nur noch: **Microsoft anmelden → Server-Adresse → Aufgabe**.

## Was im Baum bleibt (und warum)

`src/main/java/**` (Mod) liegt weiter im Repo, bis der Client-Agent nachweislich eine Aufgabe
erledigt. Grund: würde der Mod jetzt gelöscht, gäbe es **kein lauffähiges Produkt**. Die Löschung
ist Teil von **CON-3** mit dem Abnahmekriterium „erster erfolgreicher Lauf über den Client-Agenten";
danach werden Mod, Gradle-Setup, RCON-Skripte und Mod-Dokumentation in einem Commit entfernt
(Historie bleibt über Tag/Branch erhalten).

## Azure-App (Microsoft-Login)

1. Azure-Portal → **App-Registrierungen** → *Neue Registrierung*
2. Kontotyp: **Nur persönliche Microsoft-Konten** (Xbox/Minecraft)
3. Plattform: **Öffentlicher Client** (Mobile & Desktop), **Device-Code-Flow erlauben**
4. Client-ID kopieren und in `~/.secrets/aibrain-web.env` eintragen:

   ```
   MS_CLIENT_ID=<client-id>
   ```

5. `systemctl restart aibrain-web` (nur Env-Änderung, kein Code-Deploy nötig).

Danach liefert `POST /api/agent/login` einen echten Geräte-Code; die Startseite zeigt Code +
`microsoft.com/link`, pollt den Status und speichert den Minecraft-Token (600) in
`web/data/ms-accounts.json`.

## Stand der Endpunkte (heute live geprüft)

| Endpunkt | Antwort ohne Konfiguration |
|---|---|
| `POST /api/agent/login` | `503 ms_not_configured` mit Anleitung (kein Fake-Erfolg) |
| `GET /api/agent/login` | gespeicherter Account oder `null` |
| `POST /api/agent/start` | `401 login_required` ohne Login |
