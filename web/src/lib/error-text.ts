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
};

export function describeError(code: string | undefined, detail: string | undefined): string {
  if (!code) return detail ?? "Unbekannter Fehler.";
  const text = TEXTS[code] ?? detail ?? code;
  return text;
}
