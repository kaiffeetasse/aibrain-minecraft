#!/usr/bin/env python3
"""Minimal RCON client for the AIBrain live test harness (stdlib only)."""
from __future__ import annotations

import argparse
import contextlib
import os
import socket
import struct
import sys
import threading
import time


def _pack(request_id: int, packet_type: int, payload: str) -> bytes:
    body = struct.pack("<ii", request_id, packet_type) + payload.encode("utf-8") + b"\x00\x00"
    return struct.pack("<i", len(body)) + body


def _recv(sock: socket.socket) -> tuple[int, int, str]:
    raw_len = sock.recv(4)
    if len(raw_len) != 4:
        raise ConnectionError("RCON connection closed")
    (length,) = struct.unpack("<i", raw_len)
    data = b""
    while len(data) < length:
        chunk = sock.recv(length - len(data))
        if not chunk:
            raise ConnectionError("RCON connection closed during packet")
        data += chunk
    request_id, packet_type = struct.unpack("<ii", data[:8])
    payload = data[8:-2].decode("utf-8", errors="replace")
    return request_id, packet_type, payload


def _log_command(command: str) -> None:
    """Jeden RCON-Befehl historisieren: nur so ist ein `tp` später beweisbar.

    Grund: der Agent kann RCON direkt aufrufen; ohne Protokoll bleibt jede
    Positionsänderung eine Vermutung. Fehler beim Schreiben dürfen den Befehl nie
    blockieren — das Log ist Beweismittel, nicht Voraussetzung.
    """
    try:
        import json
        from datetime import datetime

        here = os.path.dirname(os.path.abspath(__file__))
        path = os.path.join(here, "..", "state", "rcon.jsonl")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        import re

        args = list(sys.argv)
        for index, value in enumerate(args):
            if value in ("--password", "-p") and index + 1 < len(args):
                args[index + 1] = "***"
        argv = " ".join(args)[:200]
        # Passwörter können auch als nacktes Argument auftauchen — alles Langalphanumerische maskieren.
        argv = re.sub(r"\b[A-Za-z0-9]{20,}\b", "***", argv)
        command_safe = re.sub(r"\b[A-Za-z0-9]{32,}\b", "***", command[:500])
        entry = {
            "ts": datetime.now().isoformat(timespec="milliseconds"),
            "command": command_safe,
            "cwd": os.getcwd(),
            "argv": argv,
        }
        with open(path, "a", encoding="utf-8") as handle:
            handle.write(json.dumps(entry, ensure_ascii=False) + "\n")
    except Exception:
        pass


def run(host: str, port: int, password: str, command: str, timeout: float = 10.0) -> str:
    _log_command(command)
    with console_lock():  # F-126: nie zwei RCON-Clients gleichzeitig
        with socket.create_connection((host, port), timeout=timeout) as sock:
            sock.settimeout(timeout)
            sock.sendall(_pack(1, 3, password))
            request_id, packet_type, _ = _recv(sock)
            if request_id == -1:
                raise PermissionError("RCON authentication failed")
            sock.sendall(_pack(2, 2, command))
            _, _, payload = _recv(sock)
            return payload


class _Session:
    """Mehrere Befehle über eine offene Verbindung — nur innerhalb von `session()`."""

    def __init__(self, sock: socket.socket) -> None:
        self._sock = sock
        self._rid = 2

    def run(self, command: str) -> str:
        _log_command(command)
        rid = self._rid
        self._rid += 1
        self._sock.sendall(_pack(rid, 2, command))
        _, _, payload = _recv(self._sock)
        return payload


@contextlib.contextmanager
def session(host: str | None = None, port: int | None = None, password: str | None = None,
            timeout: float = 20.0):
    """Offene RCON-Sitzung für Batch-Leser (F-128).

    Batch-Sonden (z. B. `surface_probe.py`) brauchen eine Verbindung für viele
    Befehle; sie dürfen sie nicht am Lock vorbei aufbauen, sonst tauschen zwei
    Prozesse wieder Antworten (F-126). Der Lock wird für die **Lebensdauer der
    Sitzung** gehalten, wie in `block_probe.Session`.
    """
    resolved_host, resolved_port, resolved_password = target(host, port, password)
    with console_lock():
        with socket.create_connection((resolved_host, resolved_port), timeout=timeout) as sock:
            sock.settimeout(timeout)
            sock.sendall(_pack(1, 3, resolved_password))
            request_id, _, _ = _recv(sock)
            if request_id == -1:
                raise PermissionError("RCON authentication failed")
            yield _Session(sock)


SECRETS = os.path.expanduser("~/.secrets/aibrain-mc.env")

# F-126: zwei gleichzeitige RCON-Verbindungen bekommen Antworten der jeweils
# anderen Verbindung (gemessen 13.12. 12:20: 21 von 120 falschen Prädikaten
# antworteten „The game time is …"). Deshalb serialisiert dieser Lock **alle**
# RCON-Sitzungen eines Rechners über `state/rcon.lock` — ein falsches
# `execute if block` ist schlimmer als eine Minute Wartezeit.
LOCK_PATH = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                          "..", "state", "rcon.lock"))
_guard = threading.RLock()
_held = 0
_handle = None


@contextlib.contextmanager
def console_lock(timeout: float | None = None):
    """Prozess- und prozessübergreifend exklusiver RCON-Zugriff (F-126)."""
    global _held, _handle
    if timeout is None:
        timeout = float(env("AIBRAIN_RCON_LOCK_TIMEOUT", default="900") or 900)
    with _guard:
        if _held == 0:
            os.makedirs(os.path.dirname(LOCK_PATH), exist_ok=True)
            handle = open(LOCK_PATH, "a+")
            import fcntl

            deadline = time.monotonic() + timeout
            while True:
                try:
                    fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                    break
                except BlockingIOError:
                    if time.monotonic() > deadline:
                        handle.close()
                        raise TimeoutError(f"RCON-Lock {LOCK_PATH} nach {timeout:.0f}s belegt")
                    time.sleep(0.2)
            _handle = handle
        _held += 1
    try:
        yield
    finally:
        with _guard:
            _held -= 1
            if _held == 0 and _handle is not None:
                import fcntl

                try:
                    fcntl.flock(_handle.fileno(), fcntl.LOCK_UN)
                finally:
                    _handle.close()
                    _handle = None


# F-110: der Dev-Server liest sein Passwort aus dem Repo-`.env`
# (`AIBRAIN_RCON_PASSWORD`), das Secrets-File gehört zur echten Welt. Wer nur den
# Host auf 127.0.0.1 setzt, schickte bisher das Prod-Passwort an den Dev-Stack
# („RCON authentication failed", sieht wie „Server down" aus).
REPO_ENV = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".env"))
LOCAL_HOSTS = {"127.0.0.1", "localhost", "::1"}


def _read_env_file(path: str) -> dict[str, str]:
    values: dict[str, str] = {}
    if not os.path.exists(path):
        return values
    with open(path, encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            values[key.strip()] = value.strip().strip('"').strip("'")
    return values


def dev_credentials(path: str = REPO_ENV) -> dict[str, str]:
    """Port/Passwort des lokalen Dev-Servers aus dem Repo-`.env` (F-110)."""
    values = _read_env_file(path)
    out: dict[str, str] = {}
    port = os.environ.get("AIBRAIN_RCON_PORT") or values.get("AIBRAIN_RCON_PORT")
    password = os.environ.get("AIBRAIN_RCON_PASSWORD") or values.get("AIBRAIN_RCON_PASSWORD")
    if port:
        out["port"] = port
    if password:
        out["password"] = password
    return out


def target(host: str | None = None, port: int | None = None, password: str | None = None,
           dev_path: str = REPO_ENV) -> tuple[str, int, str]:
    """Ein RCON-Ziel: lokaler Host ⇒ Dev-`.env`, sonst Secrets-File (F-110).

    Explizit übergebene Werte gewinnen immer; die Auflösung hängt nur am Host,
    damit das Prod-Ziel nie versehentlich das Dev-Passwort bekommt.
    """
    resolved_host = host or env("AIBRAIN_MC_RCON_HOST", "AIBRAIN_RCON_HOST", default="127.0.0.1")
    dev = dev_credentials(dev_path) if resolved_host in LOCAL_HOSTS else {}
    resolved_port = port or int(dev.get("port") or env("AIBRAIN_MC_RCON_PORT", "AIBRAIN_RCON_PORT",
                                                      default="25575"))
    resolved_password = password or dev.get("password") or env("AIBRAIN_MC_RCON_PASSWORD",
                                                               "AIBRAIN_RCON_PASSWORD",
                                                               default="aibrain-test")
    return resolved_host, resolved_port, resolved_password

# Namen, die aus dem Secrets-File stammen (nicht aus dem echten Prozess-Env).
# F-101: `env()` fragte den Secrets-Namen zuerst, dadurch wurde ein explizit
# gesetztes `AIBRAIN_RCON_PORT=25576` still verworfen und der Aufruf ging an den
# Produktionsserver („0 of a max of 10") statt an den Dev-Stack („max of 20").
_SECRETS_FILLED: set[str] = set()


def load_secrets(path: str = SECRETS) -> None:
    """Secrets-File als Default laden — os.environ gewinnt, nie überschreiben.

    Ohne das startet `python3 scripts/rcon.py "list"` mit Host 127.0.0.1 und
    Passwort `aibrain-test` und meldet „authentication failed", obwohl Server und
    Secrets in Ordnung sind (F-081). Die anderen Skripte lesen das File längst selbst.
    """
    if not os.path.exists(path):
        return
    with open(path, encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            key = key.strip()
            if key in os.environ:
                continue
            os.environ[key] = value.strip().strip('"').strip("'")
            _SECRETS_FILLED.add(key)


def env(*names: str, default: str = "") -> str:
    """Erster gesetzter Name gewinnt — aber echter Prozess-Env schlägt das Secrets-File.

    Reihenfolge: (1) Namen, die der Aufrufer selbst gesetzt hat (in der übergebenen
    Reihenfolge, also `AIBRAIN_MC_*` vor `AIBRAIN_*`), (2) Namen aus dem Secrets-File,
    (3) Default. Ohne Stufe (1) gewinnt ein Teilsatz still das Falsche (F-101).
    """
    for name in names:
        value = os.environ.get(name)
        if value and name not in _SECRETS_FILLED:
            return value
    for name in names:
        value = os.environ.get(name)
        if value:
            return value
    return default


# Beim Import laden, nicht erst in main(): Skripte wie block_probe.py und
# bauabnahme.py setzen ihre argparse-Defaults über `env()` — ohne diesen Aufruf
# lasen sie die hartkodierten Fallbacks 127.0.0.1/`aibrain-test` und jeder
# dokumentierte CLI-Aufruf scheiterte mit „Connection refused\" (F-082).
load_secrets()


def main() -> int:
    load_secrets()
    parser = argparse.ArgumentParser()
    parser.add_argument("command")
    parser.add_argument("--host", default=None)
    parser.add_argument("--port", type=int, default=None)
    parser.add_argument("--password", default=None)
    args = parser.parse_args()
    # F-110: Host 127.0.0.1 ⇒ Port/Passwort aus dem Repo-`.env`, nicht aus den Prod-Secrets.
    host, port, password = target(args.host, args.port, args.password)
    try:
        print(run(host, port, password, args.command))
    except Exception as exc:  # noqa: BLE001 - CLI should print a clean error
        print(f"RCON error ({host}:{port}): {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
