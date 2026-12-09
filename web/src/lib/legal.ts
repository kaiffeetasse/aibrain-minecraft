/**
 * BIZ-5: legal texts as data, so the pages, the footer and the tests use one
 * source. The texts are a *draft* for the lawyer review (docs/LEGAL.md) — the
 * pages say so in a banner, and every open item is marked with «…».
 *
 * Facts in the privacy text come from the code, not from imagination:
 * cookie 12 h (lib/auth.ts), session 2 h in memory (lib/session.ts), audit with
 * IP shortened to /24 (lib/audit.ts), quota counters in data/accounts.json.
 */

export const DISCLAIMER_DE =
  "Kein offizielles Minecraft-Produkt. Nicht von Mojang oder Microsoft genehmigt oder mit ihnen verbunden.";

export const DISCLAIMER_EN =
  "NOT AN OFFICIAL MINECRAFT PRODUCT. NOT APPROVED BY OR ASSOCIATED WITH MOJANG OR MICROSOFT.";

export type LegalSection = {
  heading: string;
  paragraphs?: string[];
  items?: string[];
};

export type LegalDoc = {
  slug: "impressum" | "datenschutz" | "agb" | "widerruf";
  title: string;
  lead: string;
  updated: string;
  sections: LegalSection[];
};

export const LEGAL_DOCS: LegalDoc[] = [
  {
    slug: "impressum",
    title: "Impressum",
    lead: "Anbieterkennzeichnung nach § 5 Digitale-Dienste-Gesetz (DDG).",
    updated: "2026-12-09",
    sections: [
      {
        heading: "Anbieter",
        paragraphs: [
          "«Name bzw. Firma eintragen»",
          "«Straße und Hausnummer»",
          "«PLZ Ort», Deutschland",
        ],
      },
      {
        heading: "Kontakt",
        paragraphs: ["E-Mail: «kontakt@… eintragen»"],
        items: ["Telefon: «optional, wird für die Anbieterkennzeichnung nicht verlangt»"],
      },
      {
        heading: "Verantwortlich für den Inhalt nach § 18 Abs. 2 MStV",
        paragraphs: ["«Name, Anschrift wie oben»"],
      },
      {
        heading: "Verbraucherstreitbeilegung",
        paragraphs: [
          "Wir sind nicht bereit und nicht verpflichtet, an Streitbeilegungsverfahren vor einer Verbraucherschlichtungsstelle teilzunehmen (§ 36 VSBG).",
        ],
      },
      {
        heading: "Haftung für Inhalte und Links",
        paragraphs: [
          "Wir erstellen die Inhalte dieser Seiten mit Sorgfalt, übernehmen aber keine Gewähr für ihre Richtigkeit, Vollständigkeit und Aktualität. Für Inhalte externer Links ist der jeweilige Anbieter verantwortlich; zum Zeitpunkt der Verlinkung waren keine Rechtsverstöße erkennbar.",
        ],
      },
      {
        heading: "Urheberrecht",
        paragraphs: [
          "Die Inhalte dieses Angebots sind urheberrechtlich geschützt. Die Namen „Minecraft\", „Mojang\" und „Microsoft\" werden nur beschreibend verwendet und gehören ihren jeweiligen Inhabern.",
        ],
      },
    ],
  },
  {
    slug: "datenschutz",
    title: "Datenschutzerklärung",
    lead: "Was wir verarbeiten, warum, wie lange — und welche Rechte du hast.",
    updated: "2026-12-09",
    sections: [
      {
        heading: "1. Verantwortlicher",
        paragraphs: [
          "«Name bzw. Firma, Anschrift, E-Mail eintragen» (siehe Impressum). Wir verarbeiten personenbezogene Daten nur nach der Datenschutz-Grundverordnung (DSGVO) und dem Bundesdatenschutzgesetz.",
        ],
      },
      {
        heading: "2. Welche Daten wir verarbeiten",
        items: [
          "Zugangscode: Der Code selbst wird nicht gespeichert. Nach dem Anmelden liegt nur eine signierte Sitzungsmarke in einem Cookie (HMAC, 12 Stunden gültig).",
          "Sitzung: Adresse und Port des Zielservers, RCON-Passwort und Bot-Name (der Spielername, mit dem der Bot im Chat auftritt). Diese Angaben stehen ausschließlich im Arbeitsspeicher des Webservers und verschwinden nach 2 Stunden ohne Aktivität oder beim Abmelden.",
          "Aufgaben: Der Text, den du eingibst, und der Zustand des Bots (Position, Inventar, Ereignisse) werden zur Ausführung an den eingestellten KI-Anbieter übermittelt.",
          "Protokoll: Ein Sicherheitsprotokoll speichert Zeitpunkt, Aktion, Ergebnis und eine gekürzte IP-Adresse (/24 bei IPv4, /48 bei IPv6). Zugangscodes und RCON-Passwörter werden nicht protokolliert.",
          "Konto und Quoten: Tarif, Monatszähler, gekaufte Aufgaben und deren Ablaufdatum sowie die Liste der freigeschalteten Serveradressen.",
        ],
        paragraphs: [
          "Rechtsgrundlagen: Vertragserfüllung (Art. 6 Abs. 1 lit. b DSGVO) für Sitzung, Aufgabe und Quoten; berechtigtes Interesse an einem sicheren Betrieb (Art. 6 Abs. 1 lit. f DSGVO) für das Sicherheitsprotokoll; Einwilligung (Art. 6 Abs. 1 lit. a DSGVO), wo wir sie im Einzelfall einholen.",
        ],
      },
      {
        heading: "3. Cookies",
        paragraphs: [
          "Wir setzen genau ein Cookie: „aibrain_session\". Es hält deine Anmeldung und ist technisch erforderlich; deshalb ist keine Einwilligung nach § 25 Abs. 2 TDDDG nötig. Es ist HttpOnly, SameSite=Strict und läuft nach 12 Stunden ab. Tracking- oder Werbe-Cookies gibt es nicht.",
        ],
      },
      {
        heading: "4. Empfänger und Auftragsverarbeiter",
        items: [
          "KI-Anbieter: Aufgabentext und Bot-Zustand gehen an den konfigurierten Sprachmodell-Anbieter (derzeit DeepSeek). Je nach Anbieter kann dabei eine Übermittlung in ein Drittland außerhalb der EU stattfinden; Grundlage sind die Standardvertragsklauseln des Anbieters.",
          "Hosting: Die Konsole läuft bei einem Hoster in der EU (Hetzner, Deutschland) auf Grundlage eines Vertrags zur Auftragsverarbeitung (Art. 28 DSGVO).",
          "Kein Verkauf, keine Weitergabe zu Werbezwecken, kein Profiling.",
        ],
      },
      {
        heading: "5. Speicherdauer",
        items: [
          "Sitzungsdaten (inkl. RCON-Passwort): nur im Arbeitsspeicher, höchstens 2 Stunden nach der letzten Aktion.",
          "Anmelde-Cookie: 12 Stunden, danach ungültig; Abmelden löscht es sofort.",
          "Sicherheitsprotokoll: «Ziel 90 Tage, danach Löschung — automatische Löschung noch offen».",
          "Konto- und Quotendaten: solange das Konto besteht; Gutschriften verfallen nach dem angegebenen Datum.",
        ],
      },
      {
        heading: "6. Deine Rechte",
        paragraphs: [
          "Du hast das Recht auf Auskunft (Art. 15), Berichtigung (Art. 16), Löschung (Art. 17), Einschränkung der Verarbeitung (Art. 18), Datenübertragbarkeit (Art. 20) und Widerspruch gegen Verarbeitungen auf Grundlage berechtigter Interessen (Art. 21 DSGVO). Eine erteilte Einwilligung kannst du jederzeit widerrufen.",
          "Außerdem kannst du dich bei einer Datenschutz-Aufsichtsbehörde beschweren, etwa bei der Behörde deines Wohnsitzes oder bei der für uns zuständigen Behörde «Bundesland eintragen».",
        ],
      },
      {
        heading: "7. Server von Dritten",
        paragraphs: [
          "Wenn du den Bot auf einem fremden Server einsetzt, verarbeitet der Betreiber dieses Servers eigene Daten (etwa deinen Spielernamen und die Verbindungs-IP). Dafür ist er verantwortlich, nicht wir. Frage ihn vorher um Erlaubnis.",
        ],
      },
    ],
  },
  {
    slug: "agb",
    title: "Allgemeine Geschäftsbedingungen",
    lead: "Die Regeln für die Nutzung von Blockmate (Entwurf).",
    updated: "2026-12-09",
    sections: [
      {
        heading: "1. Geltungsbereich",
        paragraphs: [
          "Diese Bedingungen gelten für alle Verträge über die Nutzung des Bot-Dienstes Blockmate zwischen «Anbieter eintragen» (nachfolgend „wir\") und dir als Nutzer. Abweichende Bedingungen erkennen wir nur an, wenn wir ihnen ausdrücklich zustimmen.",
        ],
      },
      {
        heading: "2. Leistung",
        items: [
          "Wir stellen einen KI-gesteuerten Spielfiguren-Dienst („Bot\") bereit, der auf einem von dir angegebenen Minecraft-Server Aufgaben ausführt und dir den Verlauf in einer Web-Konsole zeigt.",
          "Wir verkaufen keinen Zugang zu einem Minecraft-Server und keine Spielinhalte. Ein Free-Tarif mit begrenztem Aufgabenkontingent steht allen angemeldeten Nutzern offen.",
          "Der Dienst ist ein Werkzeug, keine Erfolgsgarantie: Ob und wie eine Aufgabe gelingt, hängt vom Server, von der Welt und vom Sprachmodell ab. Ein bestimmtes Ergebnis schulden wir nicht.",
        ],
      },
      {
        heading: "3. Vertragsschluss und Preise",
        paragraphs: [
          "Der Vertrag kommt mit deiner Bestellung und unserer Bestätigung zustande. Es gelten die zum Bestellzeitpunkt angezeigten Preise. Derzeit geplant: 50 Aufgaben für 4,99 € (einmalig) und der Spezialist „Holzfäller\" für 3,99 € pro Monat. Solange die Kleinunternehmerregelung nach § 19 UStG gilt, wird keine Umsatzsteuer ausgewiesen und keine Umsatzsteuer-Identifikationsnummer angegeben.",
          "Die Zahlung läuft über einen Zahlungsdienstleister; dessen Bedingungen gelten zusätzlich. «Zahlungsdienstleister und Endpreise vor Verkauf eintragen».",
        ],
      },
      {
        heading: "4. Pflichten bei der Nutzung",
        items: [
          "Du darfst den Bot nur auf Servern einsetzen, für die du die Erlaubnis des Betreibers hast, und nur mit einem Minecraft-Konto, das dir gehört.",
          "Untersagt sind: Umgehen von Anti-Cheat- oder Schutzmaßnahmen, Stören fremder Bauwerke ohne Erlaubnis, Belästigung anderer Spieler, automatisierte Angriffe oder Scans fremder Netze.",
          "Du bist für die Sicherheit deines Zugangscodes verantwortlich. Melde uns einen Verdacht auf Missbrauch sofort.",
        ],
      },
      {
        heading: "5. Verfügbarkeit und Wartung",
        paragraphs: [
          "Wir bemühen uns um eine hohe Verfügbarkeit, können sie aber nicht garantieren. Wartungsarbeiten kündigen wir an, wenn sie absehbar sind. Ein Anspruch auf eine bestimmte Laufzeit oder Erreichbarkeit besteht nicht; bei längerem Ausfall erstatten wir nach billigem Ermessen nicht genutzte Aufgaben.",
        ],
      },
      {
        heading: "6. Haftung",
        paragraphs: [
          "Wir haften unbeschränkt bei Vorsatz und grober Fahrlässigkeit, bei der Verletzung von Leben, Körper oder Gesundheit sowie nach dem Produkthaftungsgesetz. Bei einfacher Fahrlässigkeit haften wir nur für die Verletzung wesentlicher Vertragspflichten und begrenzt auf den vertragstypischen, vorhersehbaren Schaden.",
          "Der Bot kann in deiner Welt handeln (Blöcke abbauen, bauen, Gegenstände bewegen). Sichere vorher, was dir wichtig ist. Für Schäden in der Spielwelt haften wir nur im Rahmen des vorstehenden Absatzes.",
        ],
      },
      {
        heading: "7. Laufzeit und Kündigung",
        paragraphs: [
          "Einmalige Task-Pakete laufen, bis das Kontingent verbraucht oder verfallen ist. Monats-Abos verlängern sich um jeweils einen Monat und sind jederzeit zum Ende des laufenden Monats kündbar. Das Recht zur außerordentlichen Kündigung aus wichtigem Grund bleibt für beide Seiten bestehen.",
        ],
      },
      {
        heading: "8. Änderungen dieser Bedingungen",
        paragraphs: [
          "Wir können diese Bedingungen mit Wirkung für die Zukunft ändern, wenn dies aus rechtlichen oder technischen Gründen nötig ist. Änderungen kündigen wir mindestens vier Wochen vorher in Textform an; du kannst ihnen widersprechen und den Vertrag bis zum Wirksamwerden kündigen.",
        ],
      },
      {
        heading: "9. Schlussbestimmungen",
        paragraphs: [
          "Es gilt deutsches Recht. Zwingende Verbraucherschutzvorschriften deines Aufenthaltsstaats bleiben unberührt. Sollte eine Bestimmung unwirksam sein, bleibt der übrige Vertrag gültig.",
          DISCLAIMER_DE,
        ],
      },
    ],
  },
  {
    slug: "widerruf",
    title: "Widerrufsbelehrung",
    lead: "Dein 14-tägiges Widerrufsrecht als Verbraucher — und was bei digitalen Inhalten gilt.",
    updated: "2026-12-09",
    sections: [
      {
        heading: "Widerrufsrecht",
        paragraphs: [
          "Du hast das Recht, binnen vierzehn Tagen ohne Angabe von Gründen diesen Vertrag zu widerrufen. Die Widerrufsfrist beträgt vierzehn Tage ab dem Tag des Vertragsabschlusses. Um dein Widerrufsrecht auszuüben, musst du uns («Name, Anschrift, E-Mail eintragen») mittels einer eindeutigen Erklärung (zum Beispiel ein Brief oder eine E-Mail) über deinen Entschluss informieren, diesen Vertrag zu widerrufen. Du kannst dafür das untenstehende Muster verwenden, musst es aber nicht. Zur Wahrung der Frist reicht es, dass du die Mitteilung über die Ausübung des Widerrufsrechts vor Ablauf der Frist absendest.",
        ],
      },
      {
        heading: "Folgen des Widerrufs",
        paragraphs: [
          "Wenn du diesen Vertrag widerrufst, erstatten wir dir alle Zahlungen, die wir von dir erhalten haben, unverzüglich und spätestens binnen vierzehn Tagen ab dem Tag, an dem die Mitteilung über deinen Widerruf bei uns eingegangen ist. Für die Rückzahlung verwenden wir dasselbe Zahlungsmittel, das du bei der ursprünglichen Transaktion eingesetzt hast; dafür entstehen dir keine Gebühren.",
        ],
      },
      {
        heading: "Vorzeitiger Beginn und Erlöschen bei digitalen Inhalten",
        paragraphs: [
          "Wir beginnen mit der Leistung erst, wenn du ausdrücklich zugestimmt hast und gleichzeitig bestätigt hast, dass du mit dem Beginn der Leistung dein Widerrufsrecht verlierst (§ 356 Abs. 5 BGB). Ohne diese ausdrückliche Zustimmung beginnt die Leistung nicht vor Ablauf der Widerrufsfrist. Nach vollständiger Erbringung und entsprechender Bestätigung ist das Widerrufsrecht ausgeschlossen.",
          "«Zustimmungs-Checkbox im Bestellvorgang ergänzen, sobald BIZ-3 (Zahlung) gebaut ist».",
        ],
      },
      {
        heading: "Muster-Widerrufsformular",
        paragraphs: [
          "An «Name, Anschrift, E-Mail»: Hiermit widerrufe ich den von mir abgeschlossenen Vertrag über den Kauf der folgenden Leistung: «Leistung eintragen». Bestellt am «Datum», erhalten am «Datum». Name des Verbrauchers, Anschrift, Datum, Unterschrift (nur bei Mitteilung auf Papier).",
        ],
      },
    ],
  },
];

export const LEGAL_LINKS = LEGAL_DOCS.map((doc) => ({ href: `/recht/${doc.slug}`, label: doc.title }));

export function legalDoc(slug: string): LegalDoc | null {
  return LEGAL_DOCS.find((doc) => doc.slug === slug) ?? null;
}
