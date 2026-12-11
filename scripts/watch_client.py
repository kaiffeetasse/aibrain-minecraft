#!/usr/bin/env python3
"""Wachhund für den Client-Agenten (aibrain-client.service).

Prüft, ob SuperAnii im Spiel ist. Wenn nicht: **Ursache prüfen, dann** Dienst
neu starten, auf den Server warten und nur dann etwas ausgeben, wenn es etwas
zu sagen gibt. Schweigen = alles in Ordnung (für Cronjobs).

F-017 (11.12.): Der Wächter startete den Dienst auch bei totem Microsoft-Token
neu; `launch_fabric.py` bricht dann mit Exit 3 ab, und jeder „Neustart" war nur
ein Startzähler (82 Starts, 15× Exit 3). Deshalb jetzt ein Vorflug:
  * `mc_token.py --check` Exit != 0  → kein Neustart (Mensch muss `ms_login.py`).
  * `systemctl show -p ExecMainStatus` == 3 → kein Neustart (dieselbe Ursache).
Der Befund wird nur bei *neuer* Ursache ausgegeben (`state/watch_client.json`),
damit der 10-Minuten-Job nicht dieselbe Zeile endlos wiederholt.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
API = "http://127.0.0.1:18799/state"
SERVICE = os.environ.get("AIBRAIN_CLIENT_SERVICE", "aibrain-client.service")
ACCOUNT = os.environ.get("AIBRAIN_ACCOUNT_FILE", "/home/kai/.secrets/aibrain-account.json")
TOKEN_SCRIPT = os.environ.get("AIBRAIN_TOKEN_SCRIPT", str(ROOT / "scripts" / "mc_token.py"))
STATE_FILE = Path(os.environ.get("AIBRAIN_WATCH_STATE", str(ROOT / "state" / "watch_client.json")))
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


def exec_status() -> str:
    result = subprocess.run(
        ["systemctl", "show", "-p", "ExecMainStatus", SERVICE],
        capture_output=True,
        text=True,
        check=False,
    )
    return result.stdout.strip().split("=", 1)[-1].strip()


def token_check() -> tuple[bool, str]:
    """Token gegen /minecraft/profile prüfen. (False, Grund) heißt: nicht starten."""
    try:
        result = subprocess.run(
            [sys.executable, TOKEN_SCRIPT, "--check", "--account-file", ACCOUNT],
            capture_output=True,
            text=True,
            check=False,
            timeout=60,
        )
    except Exception as exc:  # noqa: BLE001 - Prüfung darf den Wächter nicht abschießen
        return False, f"Token-Prüfung nicht ausführbar ({exc})"
    if result.returncode == 0:
        return True, "Token gültig"
    lines = [ln for ln in (result.stdout + result.stderr).strip().splitlines() if ln.strip()]
    return False, lines[-1] if lines else f"Token-Prüfung Exit {result.returncode}"


def block_reason() -> str | None:
    """Grund, warum ein Neustart nichts bringt — oder None (= starten erlaubt)."""
    status = exec_status()
    if status == "3":
        return "Dienst endet mit Exit 3 (Token tot, launch_fabric.py)"
    ok, detail = token_check()
    if not ok:
        return f"Microsoft-Token ungültig — {detail}"
    return None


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


def report_blocked(reason: str) -> int:
    """Befund nur bei neuer Ursache ausgeben (10-Minuten-Job, kein Spam)."""
    previous = ""
    try:
        previous = json.loads(STATE_FILE.read_text()).get("reason", "")
    except Exception:  # noqa: BLE001 - fehlende/kaputte Datei = noch nie gemeldet
        previous = ""
    if previous == reason:
        return 0
    try:
        STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
        STATE_FILE.write_text(json.dumps({"reason": reason, "at": time.strftime("%Y-%m-%dT%H:%M:%S")}))
    except OSError:
        pass
    print(
        f"Kein Client-Neustart: {reason}. Neustart wäre nur ein Startzähler (F-017) — "
        f"Einloggen: ~/.local/venvs/mclogin/bin/python scripts/ms_login.py, "
        f"danach startet aibrain-client-account.path den Dienst selbst."
    )
    # Exit 0: der Befund ist bekannt und dokumentiert; kein Cron-Fehlalarm.
    return 0


def main() -> int:
    current = state()
    if current.get("inGame") and float(current.get("health") or 0) > 0:
        return 0

    # Laeuft gerade ein Start (Boot dauert ~60 s), nicht dazwischenfunken.
    if unit_state() in ("activating", "deactivating", "reloading"):
        after = wait_for_game()
        if after.get("inGame"):
            return 0

    reason = block_reason()
    if reason:
        return report_blocked(reason)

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
