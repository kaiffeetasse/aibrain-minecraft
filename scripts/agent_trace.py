#!/usr/bin/env python3
"""Strukturierte Spur des Agenten: jede Anfrage, jeder Tool-Aufruf, jede Antwort.

Warum: im Web-Log soll stehen, was der Agent wirklich gedacht und getan hat — nicht
nur der letzte Satz. Drei Quellen werden getrennt geschrieben und im Web zu einem
Strom zusammengeführt:

  state/agent-YYYY-MM-DD.jsonl   LLM-Anfragen/-Antworten, Tool-Aufrufe, Ergebnis
  state/motion-YYYY-MM-DD.jsonl  Positionen, Sprünge, Reconnects
  state/rcon.jsonl               jeder RCON-Befehl

Schreiben ist best effort: eine fehlende Spur darf den Lauf nie stoppen.
"""
from __future__ import annotations

import json
import os
from datetime import datetime
from pathlib import Path

STATE = Path(os.environ.get("AIBRAIN_STATE_DIR") or Path(__file__).resolve().parent.parent / "state")


def _redact(value):
    """API-Keys und Passwörter nie in die Spur schreiben."""
    if isinstance(value, dict):
        return {key: ("***" if any(token in key.lower() for token in ("key", "token", "password", "secret"))
                      else _redact(item)) for key, item in value.items()}
    if isinstance(value, list):
        return [_redact(item) for item in value]
    return value


def emit(kind: str, **fields) -> None:
    try:
        STATE.mkdir(parents=True, exist_ok=True)
        entry = {"ts": datetime.now().isoformat(timespec="milliseconds"), "type": kind, **_redact(fields)}
        path = STATE / f"agent-{datetime.now():%Y-%m-%d}.jsonl"
        with path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(entry, ensure_ascii=False) + "\n")
    except Exception:
        pass


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Trace-Ereignis schreiben (Debug/Smoke-Test)")
    parser.add_argument("message", nargs="*", help="Freitext")
    parser.add_argument("--kind", default="note")
    args = parser.parse_args()
    emit(args.kind, text=" ".join(args.message) or "leer")
    print("trace:", STATE / f"agent-{datetime.now():%Y-%m-%d}.jsonl")
