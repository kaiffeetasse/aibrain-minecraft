#!/usr/bin/env python3
"""Wachhund für den Client-Agenten (aibrain-client.service).

Prüft, ob SuperAnii im Spiel ist. Wenn nicht: Dienst neu starten, auf den
Server warten und nur dann etwas ausgeben, wenn es etwas zu sagen gibt.
Schweigen = alles in Ordnung (für Cronjobs).
"""

from __future__ import annotations

import json
import subprocess
import sys
import time
import urllib.request

API = "http://127.0.0.1:18799/state"
SERVICE = "aibrain-client.service"
WAIT_SECONDS = 150


def state() -> dict:
    try:
        with urllib.request.urlopen(API, timeout=5) as response:
            return json.loads(response.read().decode())
    except Exception:  # noqa: BLE001 - Dienst kann komplett weg sein
        return {}


def unit_state() -> str:
    result = subprocess.run(["systemctl", "is-active", SERVICE], capture_output=True, text=True, check=False)
    return result.stdout.strip()


def restart() -> None:
    # Ein haengender auto-restart (SubState auto-restart) blockiert sonst jeden
    # neuen Startversuch: erst failed-State loeschen, dann sauber starten.
    subprocess.run(["sudo", "-n", "systemctl", "reset-failed", SERVICE], check=False, timeout=30)
    subprocess.run(["sudo", "-n", "systemctl", "restart", SERVICE], check=False, timeout=60)


def wait_for_game() -> dict:
    deadline = time.time() + WAIT_SECONDS
    while time.time() < deadline:
        current = state()
        if current.get("inGame"):
            return current
        time.sleep(5)
    return state()


def main() -> int:
    current = state()
    if current.get("inGame") and float(current.get("health") or 0) > 0:
        return 0

    # Laeuft gerade ein Start (Boot dauert ~60 s), nicht dazwischenfunken.
    if unit_state() in ("activating", "deactivating", "reloading"):
        after = wait_for_game()
        if after.get("inGame"):
            return 0

    restart()
    after = wait_for_game()
    if after.get("inGame"):
        print(f"Client war nicht im Spiel — neu gestartet, wieder online (HP {after.get('health')}).")
        return 0

    print(
        "Client ist offline und kam nach dem Neustart nicht ins Spiel. "
        f"Letzter Zustand: {json.dumps(after, ensure_ascii=False)[:200]}"
    )
    return 1


if __name__ == "__main__":
    sys.exit(main())
