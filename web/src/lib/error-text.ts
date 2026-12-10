/** German texts for the API error codes the console can return (WEB-2). */
const TEXTS: Record<string, string> = {
  web_token_not_configured:
    "Auf dem Server ist kein AIBRAIN_WEB_TOKEN gesetzt. Die Konsole ist gesperrt, bis der Betreiber einen Token einträgt.",
  unauthorized: "Control-Token fehlt oder ist falsch.",
  too_many_auth_failures: "Zu viele Fehlversuche. Bitte eine Minute warten.",
  target_not_allowed: "Diese Adresse liegt in einem internen Netz und ist nicht erlaubt.",
  invalid_server: "Server-Adresse prüfen: nur Buchstaben, Ziffern, Punkte und Bindestriche.",
  unreachable: "Der Server ist nicht erreichbar. Adresse und Port prüfen.",
  no_session: "Noch keine Session. Erst verbinden.",
  quota_exhausted: "Monatskontingent verbraucht. Task-Paket kaufen oder bis zum Monatswechsel warten.",
  role_not_allowed: "Dieser Tarif braucht eine Spezialisten-Rolle.",
  role_not_entitled:
    "Diese Rolle ist in deinem Tarif nicht enthalten. Der Spezialist-Tarif umfasst genau eine Rolle; alle Rollen gibt es im Allrounder-Tarif.",
  server_not_whitelisted: "Dieser Server ist für den Free-Tarif nicht freigeschaltet. Nur eigene Server sind erlaubt.",
  task_rejected: "Der Agent ist belegt oder konnte die Aufgabe nicht starten — es wurde nichts berechnet.",
  // 409 aus /api/session: die Antwort nennt die laufende Aufgabe im detail-Feld.
  busy: "Der Agent arbeitet noch an einer Aufgabe — stoppen oder warten.",
  queue_full: "Die Warteschlange ist voll (5 Aufgaben). Warte, bis eine erledigt ist.",
  not_connected: "Der Client ist noch nicht auf dem Server. Die Aufgabe wartet, bis er beigetreten ist.",
  rcon_failed: "Der Server hat nicht geantwortet. Die Aufgabe wurde nicht berechnet.",
  rcon_busy: "Der Server beantwortet gerade eine andere Anfrage. Bitte in einem Moment noch einmal.",
  consent_required: "Bestätige, dass du den Server betreibst oder die Erlaubnis dazu hast.",
  invalid_username: "Bot-Name: 3–16 Zeichen, nur Buchstaben, Ziffern und Unterstrich.",
  invalid_memory: "Speichergröße: 1G bis 4G.",
  duplicate_session: "Für diesen Server läuft bereits ein Bot mit diesem Namen.",
  pool_full: "Alle Bot-Plätze sind belegt. Eine Session beenden oder später erneut versuchen.",
  insufficient_memory: "Auf dem Bot-Host ist zu wenig freier Speicher für einen weiteren Client.",
  manager_not_configured: "Der Client-Manager ist nicht verbunden (AIBRAIN_MANAGER_URL/TOKEN auf dem Server setzen).",
  manager_unreachable: "Der Client-Manager antwortet nicht. Auf dem Bot-Host prüfen, ob er läuft.",
  manager_error: "Der Client-Manager hat einen Fehler gemeldet.",
  not_online: "Die Session ist noch nicht online.",
  client_unreachable: "Der Bot-Client antwortet nicht mehr. Log prüfen.",
  join_timeout: "Der Bot konnte nicht beitreten. Meist Whitelist (Groß-/Kleinschreibung), online-mode=true oder falsche Adresse.",
  whitelist: "Der Server hat diesen Namen nicht auf der Whitelist. Groß- und Kleinschreibung zählen.",
  online_mode: "Der Server verlangt ein Microsoft-Konto (online-mode=true); das kann der Bot noch nicht.",
  version_mismatch: "Der Server läuft auf einer nicht unterstützten Minecraft-Version (aktuell: 26.4).",
  crashed: "Der Client-Prozess ist beendet. Log unter der Session prüfen.",
  kicked: "Der Server hat den Bot mehrfach getrennt.",
  invalid_coordinates: "Koordinaten als ganze Zahlen eintragen.",
  invalid_action: "Unbekannte Aktion.",
};

export function describeError(code: string | undefined, detail: string | undefined): string {
  if (!code) return detail ?? "Unbekannter Fehler.";
  const text = TEXTS[code] ?? detail ?? code;
  return text;
}
