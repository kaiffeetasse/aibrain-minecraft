#!/usr/bin/env python3
"""Letzter Ausweg, wenn die Regeln einen Satz nicht verstehen: ein kostenloses Modell zerlegt ihn in Etappen.

Es darf nur waehlen, was der Koerper kann, und alles wird geprueft. Ein falscher Schritt verwirft den ganzen Plan.
Ans Modell gehen der Satz und das Inventar, keine Spielernamen und keine Serveradresse.

  python3 brain/planer.py "ich brauche Licht für meine Höhle"    # ausprobieren, ohne Minecraft
"""
from __future__ import annotations

import json
import sys
import threading
import urllib.error
import urllib.request
from pathlib import Path
from typing import Callable

from verstehen import HOECHSTENS, WOERTER, Etappe

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import modelle  # noqa: E402  Schluessel kommt von dort

API = "https://openrouter.ai/api/v1/chat/completions"
MODELLE = ("z-ai/glm-5.3:free", "nvidia/nemotron-3-ultra-550b-a55b:free", "google/gemma-4-31b-it:free")
NICHT_VERSTANDEN = "Das habe ich nicht verstanden. Sag es bitte einfacher, zum Beispiel „hol mir 64 Holz“."
AUFTRAG = """Du planst für einen Minecraft-Bot (Vanilla 1.21.1, Überleben). Zerlege den Wunsch des Spielers in höchstens \
8 Etappen. Es gibt nur diese Arten:
{"art":"holen","was":"<Gegenstand>","anzahl":<1 bis 1000>}  sammelt oder craftet, besorgt Zutaten und Werkzeug selbst
{"art":"bringen","was":"<Gegenstand>","anzahl":<Zahl>}  wirft es dem Spieler hin, vorher muss es geholt sein
{"art":"kommen"}  zum Spieler gehen
{"art":"folgen"}  dem Spieler folgen, bis er stopp sagt, nur als letzte Etappe
{"art":"gehen","ziel":[x,y,z]}  nur mit Koordinaten, die der Spieler genannt hat
<Gegenstand> ist die englische Minecraft-ID ohne "minecraft:", für beliebiges Holz "log", für Bretter "planks".
Zutaten nicht einzeln holen, wenn das Ergebnis craftbar ist. Will der Spieler etwas haben, endet der Plan mit "bringen".
Bauen, Felder bestellen, Truhen einräumen, kämpfen und Tiere halten kann der Bot noch nicht. Verlangt der Wunsch so \
etwas, oder ist er unklar, gib keine Etappen zurück, sondern in "antwort" einen kurzen Satz auf Deutsch: was nicht geht \
oder was du wissen musst. Tu nie so, als ginge es.
Antworte nur mit JSON: {"etappen":[...],"antwort":""}"""


def bereit() -> bool:
    try:
        return bool(modelle._key())
    except modelle.NoModel:
        return False


def lesen(text: str, katalog: dict) -> tuple[list[Etappe], str]:
    """(Etappen, Antwort). Genau eines von beiden ist gefuellt."""
    try:
        plan = json.loads(text[text.index("{"):text.rindex("}") + 1])
        roh, antwort = plan["etappen"] or [], plan.get("antwort") or ""
        etappen = [_etappe(e, katalog) for e in roh]
    except (ValueError, KeyError, TypeError, AttributeError):
        return [], NICHT_VERSTANDEN
    if not etappen or len(etappen) > 8:
        return [], str(antwort)[:180] or NICHT_VERSTANDEN
    return etappen, ""


def _etappe(roh: dict, katalog: dict) -> Etappe:
    art = roh["art"]
    if art in ("kommen", "folgen"):
        return Etappe(art, ziel="Spieler")
    if art == "gehen":
        ziel = roh["ziel"]
        if not isinstance(ziel, list) or len(ziel) not in (2, 3) or any(type(zahl) is not int for zahl in ziel):
            raise ValueError("ziel")
        return Etappe("gehen", ziel=ziel)
    if art not in ("holen", "bringen") or roh["was"] not in katalog:
        raise ValueError("art oder Gegenstand")
    if type(roh["anzahl"]) is not int or not 1 <= roh["anzahl"] <= HOECHSTENS:
        raise ValueError("anzahl")
    return Etappe(art, roh["was"], roh["anzahl"], "Spieler" if art == "bringen" else None)


def _frage(modell: str, satz: str, inventar: dict) -> str:
    daten = {"model": modell, "temperature": 0, "max_tokens": 3000, "messages": [
        {"role": "system", "content": AUFTRAG},
        {"role": "user", "content": f"Inventar: {json.dumps(inventar)}\nWunsch: {satz}"}]}
    anfrage = urllib.request.Request(API, json.dumps(daten).encode(), {
        "Authorization": f"Bearer {modelle._key()}", "Content-Type": "application/json"})
    with urllib.request.urlopen(anfrage, timeout=45) as antwort:
        return json.loads(antwort.read())["choices"][0]["message"]["content"] or ""


def planen(satz: str, katalog: dict, zustand: dict, modelle_: tuple[str, ...] = MODELLE) -> tuple[list[Etappe], str]:
    for modell in modelle_:
        try:
            etappen, antwort = lesen(_frage(modell, satz, zustand.get("inventar", {})), katalog)
        except (urllib.error.URLError, OSError, ValueError, KeyError, IndexError, TypeError) as fehler:
            print(f"[planer] {modell}: {fehler}", file=sys.stderr, flush=True)
            continue
        if etappen or antwort != NICHT_VERSTANDEN:
            return etappen, antwort
    return [], NICHT_VERSTANDEN


def fragen(satz: str, katalog: dict, zustand: dict, fertig: Callable[[list[Etappe], str], None]) -> None:
    """Im Hintergrund, damit "stopp" sofort wirkt. Meldet sich immer, sonst haengt der Auftrag fuer immer."""
    def arbeit() -> None:
        try:
            ergebnis = planen(satz, katalog, zustand)
        except Exception as fehler:
            print(f"[planer] {type(fehler).__name__}: {fehler}", file=sys.stderr, flush=True)
            ergebnis = [], "Zum Planen fehlt mir gerade das Modell. " + NICHT_VERSTANDEN
        fertig(*ergebnis)

    threading.Thread(target=arbeit, daemon=True).start()


if __name__ == "__main__":
    if not bereit():
        raise SystemExit("OPENROUTER_API_KEY fehlt")
    for _modell in MODELLE:
        print(_modell, *planen(" ".join(sys.argv[1:]), {name: [name] for name in WOERTER}, {}, (_modell,)), sep="\n  ")
