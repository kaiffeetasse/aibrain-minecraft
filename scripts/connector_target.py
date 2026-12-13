#!/usr/bin/env python3
"""Ein Ziel für alle Bau-Skripte — Port aus `--port`, `AIBRAIN_PORT` oder 18799 (F-103).

Warum: `toolchain.py` konnte den Dev-Stack (`:18800`) ansprechen, die übrigen
Bau-Skripte hatten `BASE = "http://127.0.0.1:18799"` fest verdrahtet. Ein Lauf
gegen den Dev-Client lief dann 280 s blind gegen einen toten Port und meldete
„kein Holz gefunden", obwohl der Client woanders lief.

Zwei Regeln, die dieses Modul durchsetzt:
1. **Ein Ziel-Flag** — jedes Skript nimmt `--port` (Default `AIBRAIN_PORT`, sonst
   18799) und baut seine URLs daraus.
2. **Ein Gate** — `require_client()` liest `/state` und bricht mit **Exit 3**
   und einer Zeile ab, wenn dort kein Client im Spiel ist. Kein stilles
   Weiterlaufen mit `pos=[0,64,0]`.

Usage im Skript:

    BASE = connector_target.base_url()
    ...
    connector_target.add_argument(ap)
    args = ap.parse_args()
    global BASE
    BASE = connector_target.target(args.port)
    connector_target.require_client()
"""
from __future__ import annotations

import json
import os
import sys
import urllib.request

DEFAULT_PORT = 18799

# Port, den target() zuletzt gesetzt hat (require_client() nutzt ihn).
_active_port: int | None = None


def default_port() -> int:
    """Port aus `AIBRAIN_PORT` (Dev-Stack: 18800), sonst Produktion 18799."""
    raw = os.environ.get("AIBRAIN_PORT")
    if raw:
        try:
            return int(raw)
        except ValueError:
            print(f"FEHLER: AIBRAIN_PORT={raw!r} ist keine Zahl (F-103)", file=sys.stderr)
            raise SystemExit(2)
    return DEFAULT_PORT


def base_url(port: int | None = None) -> str:
    return f"http://127.0.0.1:{port if port is not None else default_port()}"


def target(port: int | None = None) -> str:
    """Setzt das Ziel und gibt die Basis-URL zurück (für `global BASE`)."""
    global _active_port
    _active_port = port if port is not None else default_port()
    return base_url(_active_port)


def active_port() -> int:
    return _active_port if _active_port is not None else default_port()


def add_argument(ap) -> None:
    ap.add_argument(
        "--port",
        type=int,
        default=default_port(),
        help="Mod-Port (18799 Produktion, 18800 Dev-Welt; Default AIBRAIN_PORT)",
    )


def state(port: int | None = None, timeout: float = 5.0) -> dict:
    url = base_url(port) + "/state"
    try:
        with urllib.request.urlopen(url, timeout=timeout) as resp:
            return json.loads(resp.read().decode() or "{}")
    except Exception as exc:  # noqa: BLE001 - jede Ursache ist hier ein „kein Client"
        return {"inGame": False, "detail": f"{type(exc).__name__}: {exc}"}


def require_client(port: int | None = None, who: str = "") -> dict:
    """Exit 3, wenn auf dem Ziel kein Client im Spiel ist (F-103)."""
    port = port if port is not None else active_port()
    st = state(port)
    if not st.get("inGame"):
        tag = f" {who}:" if who else ""
        print(
            f"FEHLER{tag} kein Client im Spiel auf {base_url(port)} "
            f"(detail={st.get('detail') or st}) — Client laeuft? (F-103)",
            file=sys.stderr,
        )
        raise SystemExit(3)
    return st
