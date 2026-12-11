#!/usr/bin/env python3
"""Hermes-Shell-Hook → Live-Log (F-019).

Hermes ruft dieses Skript für jedes Hook-Ereignis mit JSON auf stdin auf:

    {"hook_event_name": "pre_tool_call", "tool_name": "terminal",
     "tool_input": {...}, "session_id": "...", "cwd": "...", "profile": "default",
     "extra": {...}}

Wire-Format: ~/.hermes/hermes-agent/agent/shell_hooks.py (_serialize_payload).
Das Skript schreibt daraus eine Zeile in state/agent-<tag>.jsonl — das Format, das
web/src/components/log-stream.tsx erwartet (llm_request, llm_response, tool_call,
run_start, run_end; unbekannte Typen zeigt die UI als Rohtext).

Regeln:
- best effort: jeder Fehler endet still mit Exit 0, der Hook darf nie einen Lauf stören
- niemals blocken: kein stdout-JSON, kein Exit 2
- Werte werden gekürzt (MAX_TEXT) und über agent_trace._redact von Schlüsseln mit
  key/token/password/secret befreit

Aktivierung (einmalig, Bestätigung durch den Menschen):
  hermes hooks test pre_tool_call  --config ...   # siehe docs/OFFEN.md F-019
"""
from __future__ import annotations

import json
import sys

MAX_TEXT = 4000
MAX_MESSAGES = 30


def _clip(value):
    """Strings kürzen, Listen/Dicts rekursiv (Datei bleibt lesbar, UI zeigt 400 Zeichen)."""
    if isinstance(value, str):
        return value if len(value) <= MAX_TEXT else value[:MAX_TEXT] + f"… (+{len(value) - MAX_TEXT} Zeichen)"
    if isinstance(value, list):
        clipped = [_clip(item) for item in value[:MAX_MESSAGES]]
        if len(value) > MAX_MESSAGES:
            clipped.append(f"… (+{len(value) - MAX_MESSAGES} Einträge)")
        return clipped
    if isinstance(value, dict):
        return {key: _clip(item) for key, item in value.items()}
    return value


def _extra(payload: dict) -> dict:
    extra = payload.get("extra")
    return extra if isinstance(extra, dict) else {}


def _result(payload: dict):
    extra = _extra(payload)
    for key in ("result", "output", "response", "observation"):
        if key in extra:
            return extra[key]
    return None


def _duration(payload: dict):
    extra = _extra(payload)
    for key in ("duration_ms", "elapsed_ms"):
        value = extra.get(key)
        if isinstance(value, (int, float)):
            return int(value)
    return None


def to_trace_entry(payload: dict) -> tuple[str, dict]:
    """Hook-Payload → (Trace-Typ, Felder) im Format des Web-Logs; wirft nie."""
    event = str(payload.get("hook_event_name") or payload.get("event") or "").strip()
    tool = payload.get("tool_name")
    args = payload.get("tool_input")
    if not isinstance(args, dict):
        args = {"args": args} if args is not None else {}

    if event in ("pre_tool_call", "on_tool_start"):
        return "tool_call", {
            "name": tool or "tool",
            "args": _clip(args),
            "phase": "start",
        }
    if event == "post_tool_call":
        return "tool_call", {
            "name": tool or "tool",
            "args": _clip(args),
            "result": _clip(_result(payload)),
            "duration_ms": _duration(payload),
            "phase": "done",
        }
    if event == "pre_llm_call":
        messages = args.get("messages") if isinstance(args, dict) else None
        return "llm_request", {
            "model": (args.get("model") if isinstance(args, dict) else None) or "?",
            "messages": _clip(messages) if isinstance(messages, list) else [],
        }
    if event == "post_llm_call":
        extra = _extra(payload)
        return "llm_response", {
            "content": _clip(extra.get("content") or extra.get("response") or ""),
            "reasoning": _clip(extra.get("reasoning") or "") or None,
            "duration_ms": _duration(payload),
        }
    return "hermes_event", {
        "event": event or "unbekannt",
        "tool_name": tool,
        "detail": _clip(_extra(payload)),
    }


def main(stdin_text: str) -> int:
    try:
        payload = json.loads(stdin_text) if stdin_text.strip() else {}
        if not isinstance(payload, dict):
            payload = {}
        kind, fields = to_trace_entry(payload)
        import os
        from pathlib import Path

        import agent_trace

        # agent_trace.STATE wird beim Import festgelegt; ein Hook muss den Wert zur Laufzeit
        # respektieren (Tests und Cron setzen AIBRAIN_STATE_DIR erst im Prozess).
        override = os.environ.get("AIBRAIN_STATE_DIR")
        if override:
            agent_trace.STATE = Path(override)
        agent_trace.emit(kind, **fields)
    except Exception:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.stdin.read()))
