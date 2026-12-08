# Chat-First-Onboarding: Muster bei Replit, Railway und Vercel (R4, WEB-8)

Stand 2026-12-09. Frage: Wie führen Werkzeuge mit komplexer Einrichtung neue Nutzer in unter einer
Minute zum ersten Ergebnis — und was davon gehört auf die Blockmate-Startseite?

## Beobachtungen (aus den Primärquellen)

**Replit** beschreibt den Einstieg als Chat, nicht als Formular: „Describe what you want in everyday
language. No code or technical knowledge required. Replit handles the rest, from planning to
deployment.“ Die Projektart (Web-App, Mobile, Slides …) ist **optional** und wird, wenn die
Beschreibung reicht, automatisch abgeleitet. Verfeinern läuft danach im selben Chat weiter.
Quelle: https://docs.replit.com/features/agent/overview (Abschnitte „What is Replit?“,
„Getting started“, Schritte 1–4).

**Railway** startet mit genau einer Entscheidung — *woher* der Code kommt: GitHub-Repo, CLI,
Docker-Image oder Template. Danach folgt entweder sofort „Deploy Now“ oder der optionale Zweig
„Add variables“; die Details sind ein **eigener** Schritt, nicht Teil des Startformulars.
Quelle: https://docs.railway.com/quick-start (Abschnitt „Deploying your project – from GitHub“,
Screenshots und Text zu „Deploy Now“ / „Add variables“).

**Vercel** hält den ersten Deploy auf einen Befehl (`vercel deploy`) bzw. den GitHub-Connect
zusammen; weitere Einstellungen sind Projektkonfiguration, nicht Einstieg. Quelle:
https://vercel.com/docs/deployments („Deployment Methods“). Sekundär (Branchenblog, nicht
offiziell): Vercel-Onboarding = Sign-up → GitHub verbinden → Repo wählen → Deploy, also eine
Kette aus je einer Entscheidung. Quelle:
https://getperspective.ai/blog/vercel-ai-native-customer-onboarding-developer-teams

## Übertragung auf WEB-8

| Muster | Quelle | Umsetzung bei Blockmate |
|---|---|---|
| Erste Eingabe ist die Aufgabe, nicht die Konfiguration | Replit | Startseite: Adresse + „Was soll er tun?“, ein Absenden |
| Konfiguration als optionaler Zweig, nicht als Pflichtfelder | Railway „Add variables“ | RCON-Passwort/Port/Zugangscode erscheinen **eine Zeile** inline, nur wenn der Server sie verlangt; Rest im „Details“-Drawer |
| Entscheidungen nacheinander, je eine Primäraktion | Vercel-Kette | Ein blauer Button pro Zustand; nach Erfolg wird die Seite ein Chat, Details wandern in den Drawer |
| Fortschritt im Klartext statt Spinner | Replit-Chat | „verbinde…“, „spawne Bot…“, „warte auf Server…“ als Chatzeile |
| Fehler erklären die nächste Handlung | Replit/Railway-Doku-Stil | Adressfeld pingt live (Version/Spieler), Fehler in einem Satz mit Hinweis |

Nicht übernommen: Konten/Login im Einstieg (kommt mit WEB-5/BIZ), Vorlagen-Galerie (kein
Äquivalent), Modellwahl (bei Blockmate serverseitig).
