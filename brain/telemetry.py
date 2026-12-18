"""Kompakte Spuren: eine Metrikzeile je Nachricht und unbekannte Saetze.

Metriken enthalten nie Nachrichtentext oder Spielernamen, nur Route, Dauer, Tokens, Cache-Treffer und Modell.
    BLOCKMATE_CACHE   Ordner fuer metrics.jsonl, unknown.jsonl und Plaene, Standard ~/.cache/blockmate
"""
from __future__ import annotations

import json
import os
import threading
import time
from pathlib import Path

SCHREIBEN = threading.Lock()


def cache_ordner() -> Path:
    return Path(os.environ.get("BLOCKMATE_CACHE") or Path.home() / ".cache/blockmate")


class Spuren:
    def __init__(self, ordner: Path | str | None = None) -> None:
        self.ordner = Path(ordner) if ordner is not None else None

    @property
    def basis(self) -> Path:
        return self.ordner if self.ordner is not None else cache_ordner()

    def metrik(self, *, route: str, ms: float, tokens: int = 0, cache_hit: bool = False,
               model: str | None = None, usd: float = 0.0) -> None:
        self._schreiben("metrics.jsonl", {
            "zeit": round(time.time(), 3), "route": route, "ms": round(max(0.0, float(ms)), 1),
            "tokens": int(tokens), "usd": round(max(0.0, float(usd)), 6),
            "cache_hit": bool(cache_hit), "model": model})

    def unbekannt(self, text: str, route: str = "") -> None:
        self._schreiben("unknown.jsonl", {"zeit": round(time.time(), 3), "text": text[:300], "route": route})

    def _schreiben(self, name: str, zeile: dict) -> None:
        try:
            with SCHREIBEN:
                pfad = self.basis / name
                pfad.parent.mkdir(parents=True, exist_ok=True)
                with pfad.open("a", encoding="utf-8") as datei:
                    datei.write(json.dumps(zeile, ensure_ascii=False) + "\n")
        except OSError:
            pass  # eine kaputte Spur darf das Spiel nie anhalten
