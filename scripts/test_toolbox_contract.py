#!/usr/bin/env python3
"""W1-Tests: einheitlicher Tool-Vertrag in toolbox.py.

Offline: normalize() fuer Erfolg/Fehler/Unbekannt/Falsche Argumente.
Live (wenn Client 127.0.0.1:18799 erreichbar): state, inventory, scan liefern
ok/value/evidence/error/retryable und ein echtes evidence-Feld.
"""
import sys
import time
import urllib.request

sys.path.insert(0, "scripts")
import toolbox  # noqa: E402


def check_contract(entry: dict, label: str) -> None:
    for key in ("ok", "value", "evidence", "error", "retryable"):
        assert key in entry, f"{label}: Feld {key} fehlt"
    assert isinstance(entry["ok"], bool), f"{label}: ok ist kein bool"
    if entry["ok"]:
        assert entry["evidence"], f"{label}: ok ohne evidence"
        assert entry["error"] == "", f"{label}: ok mit error"


def offline() -> None:
    good = toolbox.normalize("state", {"ok": True, "pos": [1, 2, 3], "evidence": "/state"})
    check_contract(good, "ok")
    assert good["pos"] == [1, 2, 3], "Zusatzfelder duerfen nicht verloren gehen"

    bad = toolbox.normalize("mine", {"ok": False, "detail": "kein Ziel"})
    check_contract(bad, "not_found")
    assert bad["error"] == "not_found", bad["error"]

    unknown = toolbox.execute("gibt_es_nicht", {})
    check_contract(unknown, "unknown")
    assert unknown["error"] == "unknown_tool", unknown["error"]

    wrong_args = toolbox.execute("scan", {"block": "stone", "radius": "viel"})
    check_contract(wrong_args, "bad_args")
    assert wrong_args["ok"] is False
    print("offline: 4/4 OK")


def live() -> bool:
    try:
        urllib.request.urlopen("http://127.0.0.1:18799/state", timeout=3).read()
    except Exception:  # noqa: BLE001
        print("live: Client nicht erreichbar - uebersprungen")
        return False
    results = {}
    for name, args in (("state", {}), ("inventory", {}),
                       ("scan", {"block": "stone", "radius": 8, "limit": 2})):
        started = time.time()
        entry = toolbox.execute(name, args)
        check_contract(entry, name)
        results[name] = (entry["ok"], entry["evidence"][:90], round(time.time() - started, 1))
        print(f"live {name}: ok={entry['ok']} t={results[name][2]}s evidence={results[name][1]}")
    assert all(v[0] for v in results.values()), f"live rot: {results}"
    print("live: 3/3 OK")
    return True


if __name__ == "__main__":
    offline()
    live()
