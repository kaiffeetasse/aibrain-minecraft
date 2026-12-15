#!/usr/bin/env python3
"""WEB-1: process manager for headless connector clients.

One HTTP API (token protected) starts, watches and stops Fabric clients. Every
client gets its own gameDir, API port and log file, so two bots never share
options.txt, saves or the LWJGL lock. The web console (WEB-2) talks only to
this manager; the client ports stay bound to 127.0.0.1.

Stdlib only (Python >= 3.10). No secrets in the repo: the token comes from
MANAGER_TOKEN or --token-file, never from meta.json/registry.json.
"""
from __future__ import annotations

import argparse
import hmac
import ipaddress
import json
import os
import re
import secrets
import shlex
import shutil
import signal
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

VERSION = "0.1.0"

SERVER_RE = re.compile(r"^[A-Za-z0-9.-]{1,253}(:[0-9]{1,5})?$")
USERNAME_RE = re.compile(r"^[A-Za-z0-9_]{3,16}$")
MEMORY_RE = re.compile(r"^[1-4]G$")
ALLOWED_ENDPOINTS = {"state", "block", "debug", "goto", "move", "mine", "place", "chat", "stop"}
# Codes that end the session immediately when the client names the reason (CON-8).
FINAL_CODES = {"whitelist", "online_mode", "version_mismatch", "port_in_use"}

# Log lines that end a session for good (docs/HANDBUCH.md, Abschnitt Harte Regeln).
LOG_PATTERNS: list[tuple[str, str]] = [
    ("you are not white-listed", "whitelist"),
    ("you are not whitelisted", "whitelist"),
    ("failed to verify username", "online_mode"),
    ("invalid session", "online_mode"),
    ("connection refused", "unreachable"),
    ("unknownhostexception", "unreachable"),
    ("connection timed out", "unreachable"),
    ("outdated server", "version_mismatch"),
    ("outdated client", "version_mismatch"),
    ("incompatible client", "version_mismatch"),
    ("bindexception", "port_in_use"),
    ("address already in use", "port_in_use"),
]

ERROR_TEXT = {
    "whitelist": "Der Server hat diesen Namen nicht auf der Whitelist (Groß-/Kleinschreibung zählt).",
    "online_mode": "Der Server verlangt ein Microsoft-Konto (online-mode=true); das kann der Bot noch nicht.",
    "unreachable": "Der Server ist nicht erreichbar. Adresse und Port prüfen.",
    "version_mismatch": "Der Server läuft nicht auf Minecraft 26.3.",
    "port_in_use": "Der Client-Port ist belegt. Anderen Lauf beenden.",
    "join_timeout": "Der Bot konnte nicht beitreten (Zeitlimit). Server-Log prüfen.",
    "crashed": "Der Client-Prozess ist unerwartet beendet.",
    "kicked": "Der Server hat den Bot mehrfach getrennt.",
    "insufficient_memory": "Zu wenig freier Speicher für einen weiteren Client.",
}


class ManagerError(Exception):
    def __init__(self, code: str, status: int = 400, detail: str | None = None):
        super().__init__(detail or code)
        self.code = code
        self.status = status
        self.detail = detail


def now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def is_private(address: str) -> bool:
    try:
        ip = ipaddress.ip_address(address.split("%")[0])
    except ValueError:
        return True
    mapped = getattr(ip, "ipv4_mapped", None)
    if mapped is not None:
        ip = mapped
    return (
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_unspecified
        or (ip.version == 4 and ip in ipaddress.ip_network("100.64.0.0/10"))
    )


def split_server(server: str) -> tuple[str, int | None]:
    if ":" in server:
        host, _, port = server.rpartition(":")
        return host, int(port)
    return server, None


def validate_target(server: str, allow_private: bool) -> None:
    host, port = split_server(server)
    if port is not None and not 1 <= port <= 65535:
        raise ManagerError("invalid_server")
    try:
        infos = socket.getaddrinfo(host, port or 25565, type=socket.SOCK_STREAM)
    except socket.gaierror as exc:
        raise ManagerError("invalid_server", detail=f"dns: {exc}") from exc
    if allow_private:
        return
    addresses = {info[4][0] for info in infos}
    if not addresses or any(is_private(address) for address in addresses):
        raise ManagerError("target_not_allowed", status=403)


def classify_log(line: str) -> str | None:
    lowered = line.lower()
    for pattern, code in LOG_PATTERNS:
        if pattern in lowered:
            return code
    return None


def mem_available_mb() -> int:
    try:
        with open("/proc/meminfo", encoding="utf-8") as handle:
            for line in handle:
                if line.startswith("MemAvailable:"):
                    return int(line.split()[1]) // 1024
    except OSError:
        pass
    return 1 << 20


def parse_range(value: str) -> tuple[int, int]:
    match = re.fullmatch(r"(\d{2,5})-(\d{2,5})", value.strip())
    if not match:
        raise SystemExit(f"MANAGER_PORT_RANGE must look like 18800-18809, got {value!r}")
    start, end = int(match.group(1)), int(match.group(2))
    if end < start:
        raise SystemExit("MANAGER_PORT_RANGE: end < start")
    return start, end


class PortPool:
    def __init__(self, low: int, high: int):
        self.low = low
        self.high = high
        self._used: set[int] = set()
        self._lock = threading.Lock()

    def allocate(self) -> int | None:
        with self._lock:
            for port in range(self.low, self.high + 1):
                if port in self._used or not self._bindable(port):
                    continue
                self._used.add(port)
                return port
            return None

    def release(self, port: int | None) -> None:
        if port is None:
            return
        with self._lock:
            self._used.discard(port)

    def reserve(self, port: int) -> None:
        with self._lock:
            self._used.add(port)

    @property
    def free(self) -> int:
        with self._lock:
            return max(0, (self.high - self.low + 1) - len(self._used))

    @staticmethod
    def _bindable(port: int) -> bool:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                sock.bind(("127.0.0.1", port))
            except OSError:
                return False
            return True


@dataclass
class Client:
    id: str
    server: str
    username: str
    port: int
    memory: str = "2G"
    label: str | None = None
    pid: int | None = None
    status: str = "starting"
    error: str | None = None
    error_code: str | None = None
    created_at: str = field(default_factory=now_iso)
    online_at: str | None = None
    stopped_at: str | None = None
    last_seen: str | None = None
    last_state: dict | None = None
    kicks: int = 0
    offline_since: float | None = None
    log_offset: int = 0

    def public(self) -> dict:
        return {
            "id": self.id,
            "server": self.server,
            "username": self.username,
            "port": self.port,
            "pid": self.pid,
            "status": self.status,
            "error": self.error,
            "errorCode": self.error_code,
            "createdAt": self.created_at,
            "onlineAt": self.online_at,
            "stoppedAt": self.stopped_at,
            "lastSeen": self.last_seen,
            "kicks": self.kicks,
            "label": self.label,
            "lastState": self.last_state,
        }

    @classmethod
    def from_dict(cls, raw: dict) -> "Client":
        known = {name for name in cls.__dataclass_fields__}  # type: ignore[attr-defined]
        return cls(**{key: value for key, value in raw.items() if key in known})


class Manager:
    def __init__(self, config: argparse.Namespace):
        self.config = config
        self.root = Path(config.root).resolve()
        self.instances = Path(config.instances).resolve() if config.instances else self.root / "bots"
        self.instances.mkdir(parents=True, exist_ok=True)
        self.pool = PortPool(*parse_range(config.port_range))
        self.clients: dict[str, Client] = {}
        self.procs: dict[str, subprocess.Popen] = {}
        self._lock = threading.RLock()
        self._stop = threading.Event()
        self._load_registry()

    # ---------- persistence ----------
    @property
    def registry_path(self) -> Path:
        return self.instances / "registry.json"

    def _load_registry(self) -> None:
        if not self.registry_path.is_file():
            return
        try:
            raw = json.loads(self.registry_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return
        for entry in raw.get("clients", []):
            client = Client.from_dict(entry)
            self.clients[client.id] = client
            if client.status in {"stopped", "failed"}:
                client.pid = None
                continue
            if client.pid and self._adoptable(client):
                self.pool.reserve(client.port)
            elif client.status not in {"stopped", "failed"}:
                # process died while the manager was away
                client.status = "failed"
                client.error_code = client.error_code or "crashed"
                client.error = client.error or ERROR_TEXT["crashed"]
                client.stopped_at = now_iso()
                client.pid = None
        self._save_registry()

    def _adoptable(self, client: Client) -> bool:
        """A restart of the manager must not orphan running clients.

        The registry stores the PID of launch_fabric.py, which waits for the
        JVM as its child; so the JVM itself is matched too (own cmdline or
        direct child). Both must carry `KnotClient` and this client's port.
        """
        if not client.pid:
            return False

        def cmdline(pid: int) -> str:
            try:
                return Path(f"/proc/{pid}/cmdline").read_bytes().replace(b"\x00", b" ").decode("utf-8", "replace")
            except OSError:
                return ""

        def matches(pid: int) -> bool:
            raw = cmdline(pid)
            return "KnotClient" in raw and f"={client.port}" in raw

        if matches(client.pid):
            return True
        try:
            children = Path(f"/proc/{client.pid}/task/{client.pid}/children").read_text().split()
        except OSError:
            return False
        return any(matches(int(child)) for child in children if child.isdigit())

    def _save_registry(self) -> None:
        with self._lock:
            payload = {"clients": [asdict(client) for client in self.clients.values()]}
        tmp = self.registry_path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(payload, indent=1), encoding="utf-8")
        tmp.replace(self.registry_path)

    def _instance_dir(self, client_id: str) -> Path:
        path = self.instances / client_id
        path.mkdir(parents=True, exist_ok=True)
        return path

    # ---------- lifecycle ----------
    def create(self, payload: dict) -> Client:
        server = str(payload.get("server", "")).strip()
        username = str(payload.get("username", "")).strip()
        memory = str(payload.get("memory") or self.config.memory)
        label = payload.get("label")
        if not SERVER_RE.fullmatch(server):
            raise ManagerError("invalid_server")
        if not USERNAME_RE.fullmatch(username):
            raise ManagerError("invalid_username")
        if not MEMORY_RE.fullmatch(memory):
            raise ManagerError("invalid_memory")
        if label is not None and (not isinstance(label, str) or len(label) > 80):
            raise ManagerError("invalid_label")
        validate_target(server, self.config.allow_private)

        with self._lock:
            active = [c for c in self.clients.values() if c.status not in {"stopped", "failed"}]
            if any(c.server == server and c.username.lower() == username.lower() for c in active):
                raise ManagerError("duplicate_session", status=409)
            if len(active) >= self.config.max_clients:
                raise ManagerError("pool_full", status=409)
            heap_mb = int(memory[:-1]) * 1024
            if mem_available_mb() < heap_mb + 512:
                raise ManagerError("insufficient_memory", status=409)
            port = self.pool.allocate()
            if port is None:
                raise ManagerError("pool_full", status=409)
            client = Client(
                id="c-" + secrets.token_hex(4),
                server=server,
                username=username,
                port=port,
                memory=memory,
                label=label,
            )
            self.clients[client.id] = client
            try:
                self._spawn(client)
            except Exception as exc:  # noqa: BLE001 - turn any start failure into a state
                self.clients.pop(client.id, None)
                self.pool.release(port)
                raise ManagerError("spawn_failed", status=502, detail=str(exc)) from exc
        self._save_registry()
        return client

    def _spawn(self, client: Client) -> None:
        instance = self._instance_dir(client.id)
        log_path = instance / "client.log"
        if log_path.exists() and log_path.stat().st_size > 5 * 1024 * 1024:
            shutil.move(log_path, instance / "client.log.1")
        launcher = shlex.split(self.config.launcher)
        command = launcher + [
            "--root", str(self.root),
            "--server", client.server,
            "--username", client.username,
            "--port", str(client.port),
            "--memory", client.memory,
            "--bind", "127.0.0.1",
            "--game-dir", str(instance),
            "--display", self.config.display,
        ]
        log = open(log_path, "ab", buffering=0)  # noqa: SIM115 - handed to the child
        env = dict(os.environ)
        env["DISPLAY"] = self.config.display
        proc = subprocess.Popen(
            command,
            stdout=log,
            stderr=subprocess.STDOUT,
            stdin=subprocess.DEVNULL,
            start_new_session=True,
            env=env,
        )
        log.close()
        client.pid = proc.pid
        client.status = "starting"
        client.log_offset = log_path.stat().st_size
        self.procs[client.id] = proc
        (instance / "meta.json").write_text(json.dumps(client.public(), indent=1), encoding="utf-8")

    def stop(self, client_id: str) -> Client:
        with self._lock:
            client = self.clients.get(client_id)
            if client is None:
                raise ManagerError("not_found", status=404)
            if client.status in {"stopped", "failed"}:
                return client
            client.status = "stopping"
            proc = self.procs.get(client_id)
        if proc is not None and proc.poll() is None:
            self._terminate(proc)
        elif proc is None and client.pid:
            # adopted after a manager restart: no Popen handle, kill the group by pid
            self._terminate_pid(client.pid)
        with self._lock:
            client.status = "stopped"
            client.stopped_at = now_iso()
            client.pid = None
            self.procs.pop(client_id, None)
            self.pool.release(client.port)
        self._save_registry()
        return client

    @staticmethod
    def _alive(pid: int) -> bool:
        """True while the process runs; a zombie counts as gone (it is reaped by its parent)."""
        try:
            raw = Path(f"/proc/{pid}/stat").read_text()
        except OSError:
            return False
        return raw.rsplit(")", 1)[1].split()[0] != "Z"

    @classmethod
    def _terminate_pid(cls, pid: int) -> None:
        try:
            os.killpg(pid, signal.SIGTERM)
        except OSError:
            return
        for _ in range(30):
            time.sleep(0.5)
            if not cls._alive(pid):
                return
        try:
            os.killpg(pid, signal.SIGKILL)
        except OSError:
            pass

    @staticmethod
    def _terminate(proc: subprocess.Popen) -> None:
        try:
            os.killpg(proc.pid, signal.SIGTERM)
        except OSError:
            proc.terminate()
        try:
            proc.wait(timeout=15)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except OSError:
                proc.kill()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                pass

    def _fail(self, client: Client, code: str, detail: str | None = None) -> None:
        with self._lock:
            if client.status in {"stopped", "failed"}:
                return
            client.status = "failed"
            client.error_code = code
            client.error = detail or ERROR_TEXT.get(code, code)
            client.stopped_at = now_iso()
        proc = self.procs.get(client.id)
        if proc is not None and proc.poll() is None:
            self._terminate(proc)

    def get(self, client_id: str) -> Client:
        client = self.clients.get(client_id)
        if client is None:
            raise ManagerError("not_found", status=404)
        return client

    def list(self) -> list[Client]:
        return list(self.clients.values())

    def logs(self, client_id: str, tail: int) -> dict:
        client = self.get(client_id)
        path = self._instance_dir(client.id) / "client.log"
        try:
            lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            lines = []
        return {"id": client.id, "lines": lines[-tail:], "truncated": len(lines) > tail}

    def proxy(self, client_id: str, endpoint: str, query: str) -> tuple[int, bytes, str]:
        client = self.get(client_id)
        if endpoint not in ALLOWED_ENDPOINTS:
            raise ManagerError("unknown_endpoint", status=404)
        if client.status not in {"online", "connecting", "disconnected"}:
            raise ManagerError("not_online", status=409)
        url = f"http://127.0.0.1:{client.port}/{endpoint}"
        if query:
            url += "?" + query
        try:
            with urllib.request.urlopen(url, timeout=2) as response:  # noqa: S310 - loopback only
                return response.status, response.read(), response.headers.get("content-type", "application/json")
        except (urllib.error.URLError, OSError) as exc:
            raise ManagerError("client_unreachable", status=502, detail=str(exc)) from exc

    # ---------- health loop ----------
    def _fetch_state(self, client: Client) -> dict | None:
        try:
            with urllib.request.urlopen(  # noqa: S310 - loopback only
                f"http://127.0.0.1:{client.port}/state", timeout=1
            ) as response:
                return json.loads(response.read().decode("utf-8"))
        except (urllib.error.URLError, OSError, ValueError):
            return None

    def _fetch_connection(self, client: Client) -> dict | None:
        """CON-8 view: phase and the last disconnect reason the client screen showed."""
        try:
            with urllib.request.urlopen(  # noqa: S310 - loopback only
                f"http://127.0.0.1:{client.port}/connection", timeout=1
            ) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except (urllib.error.URLError, OSError, ValueError):
            return None
        return payload if isinstance(payload, dict) else None

    def _scan_log(self, client: Client) -> None:
        path = self._instance_dir(client.id) / "client.log"
        try:
            size = path.stat().st_size
        except OSError:
            return
        if size < client.log_offset:  # truncated/rotated
            client.log_offset = 0
        if size == client.log_offset:
            return
        with open(path, "rb") as handle:
            handle.seek(client.log_offset)
            chunk = handle.read(256 * 1024).decode("utf-8", "replace")
            client.log_offset = handle.tell()
        for line in chunk.splitlines():
            code = classify_log(line)
            if code:
                self._fail(client, code)
                return

    def tick(self) -> None:
        changed = False
        for client in list(self.clients.values()):
            if client.status in {"stopped", "failed", "stopping"}:
                continue
            proc = self.procs.get(client.id)
            state = self._fetch_state(client)
            if state is not None:
                with self._lock:
                    client.last_state = state
                    client.last_seen = now_iso()
                    if state.get("inGame"):
                        if client.status != "online":
                            client.online_at = client.online_at or now_iso()
                        if client.status != "online":
                            changed = True
                        client.status = "online"
                        client.offline_since = None
                    elif client.status == "online":
                        client.offline_since = client.offline_since or time.monotonic()
                        if time.monotonic() - client.offline_since > 10 and client.status != "disconnected":
                            client.status = "disconnected"
                            changed = True
                    else:
                        client.status = "connecting"
            if client.status in {"starting", "connecting"}:
                connection = self._fetch_connection(client)
                info = (connection or {}).get("lastDisconnect") or {}
                reason = str(info.get("reason") or "").strip() if isinstance(info, dict) else ""
                code = classify_log(reason) if reason else None
                if code in FINAL_CODES:
                    self._fail(client, code, reason[:200])
                    self.pool.release(client.port)
                    self.procs.pop(client.id, None)
                    client.pid = None
                    changed = True
                    continue
            self._scan_log(client)
            if client.status == "failed":
                self.pool.release(client.port)
                self.procs.pop(client.id, None)
                client.pid = None
                changed = True
                continue
            if proc is not None and proc.poll() is not None:
                self._scan_log(client)
                if client.status != "failed":
                    self._fail(client, "crashed", f"exit code {proc.returncode}")
                self.pool.release(client.port)
                self.procs.pop(client.id, None)
                changed = True
                continue
            started = datetime.fromisoformat(client.created_at.replace("Z", "+00:00")).timestamp()
            if client.status in {"starting", "connecting"} and time.time() - started > self.config.join_timeout:
                self._fail(client, "join_timeout")
                self.pool.release(client.port)
                self.procs.pop(client.id, None)
                changed = True
        if changed:
            self._save_registry()

    def health_loop(self) -> None:
        while not self._stop.wait(2):
            try:
                self.tick()
            except Exception as exc:  # noqa: BLE001 - the loop must survive
                print(f"health loop error: {exc}", file=sys.stderr, flush=True)

    def shutdown(self) -> None:
        self._stop.set()
        for client in list(self.clients.values()):
            if client.status in {"stopped", "failed"}:
                continue
            proc = self.procs.get(client.id)
            if proc is not None and proc.poll() is None:
                self._terminate(proc)
            client.status = "stopped"
            client.stopped_at = now_iso()
            client.pid = None
        self._save_registry()


class Handler(BaseHTTPRequestHandler):
    manager: Manager
    token: str
    server_version = f"aibrain-client-manager/{VERSION}"

    def log_message(self, fmt: str, *args) -> None:  # noqa: A003 - stdlib signature
        if self.path.startswith("/health"):
            return
        super().log_message(fmt, *args)

    # ---------- helpers ----------
    def _json(self, payload: dict, status: int = 200) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(body)))
        self.send_header("cache-control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _error(self, code: str, status: int, detail: str | None = None) -> None:
        body = {"error": code}
        if detail:
            body["detail"] = detail
        self._json(body, status)

    def _authorized(self) -> bool:
        header = self.headers.get("authorization", "")
        prefix = "bearer "
        supplied = header[len(prefix):] if header.lower().startswith(prefix) else self.headers.get("x-manager-token", "")
        return bool(self.token) and hmac.compare_digest(supplied, self.token)

    def _body(self) -> dict:
        length = int(self.headers.get("content-length") or 0)
        if length <= 0 or length > 8192:
            raise ManagerError("invalid_body")
        try:
            raw = json.loads(self.rfile.read(length).decode("utf-8"))
        except ValueError as exc:
            raise ManagerError("invalid_json") from exc
        if not isinstance(raw, dict):
            raise ManagerError("invalid_body")
        return raw

    def _route(self) -> tuple[list[str], str, str]:
        parsed = urllib.parse.urlsplit(self.path)
        return [part for part in parsed.path.split("/") if part], parsed.query, parsed.path

    def _dispatch(self, method: str) -> None:
        parts, query, path = self._route()
        if path == "/health":
            payload: dict = {"ok": True, "version": VERSION}
            if self._authorized():
                clients = self.manager.list()
                payload.update(
                    clients=sum(1 for c in clients if c.status not in {"stopped", "failed"}),
                    max=self.manager.config.max_clients,
                    ports={
                        "from": self.manager.pool.low,
                        "to": self.manager.pool.high,
                        "free": self.manager.pool.free,
                    },
                )
            self._json(payload)
            return
        if not self._authorized():
            self._error("unauthorized", 401)
            return
        try:
            if parts == ["clients"] and method == "GET":
                self._json({"clients": [client.public() for client in self.manager.list()]})
                return
            if parts == ["clients"] and method == "POST":
                client = self.manager.create(self._body())
                self._json(client.public(), 201)
                return
            if len(parts) >= 2 and parts[0] == "clients":
                client_id = parts[1]
                client = self.manager.get(client_id)
                if len(parts) == 2 and method == "GET":
                    self._json(client.public())
                    return
                if len(parts) == 2 and method == "DELETE":
                    stopped = self.manager.stop(client_id)
                    self._json({"id": stopped.id, "status": stopped.status}, 202)
                    return
                if parts[2:] == ["logs"] and method == "GET":
                    tail = urllib.parse.parse_qs(query).get("tail", ["200"])[0]
                    try:
                        count = max(1, min(2000, int(tail)))
                    except ValueError as exc:
                        raise ManagerError("invalid_tail") from exc
                    self._json(self.manager.logs(client_id, count))
                    return
                if len(parts) >= 4 and parts[2] == "api" and method == "GET":
                    status, body, content_type = self.manager.proxy(client_id, parts[3], query)
                    self.send_response(status)
                    self.send_header("content-type", content_type)
                    self.send_header("content-length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                    return
            self._error("not_found", 404)
        except ManagerError as exc:
            self._error(exc.code, exc.status, exc.detail)

    def do_GET(self) -> None:  # noqa: N802 - stdlib
        self._dispatch("GET")

    def do_POST(self) -> None:  # noqa: N802 - stdlib
        self._dispatch("POST")

    def do_DELETE(self) -> None:  # noqa: N802 - stdlib
        self._dispatch("DELETE")


def resolve_token(args: argparse.Namespace) -> str:
    if args.token:
        return args.token
    if args.token_file:
        try:
            return Path(args.token_file).read_text(encoding="utf-8").strip()
        except OSError as exc:
            raise SystemExit(f"cannot read token file: {exc}") from exc
    return os.environ.get("MANAGER_TOKEN", "").strip()


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Connector client manager (WEB-1)")
    parser.add_argument("--bind", default=os.environ.get("MANAGER_BIND", "127.0.0.1"))
    parser.add_argument("--port", type=int, default=int(os.environ.get("MANAGER_PORT", "18790")))
    parser.add_argument("--token", default="", help="bearer token (else MANAGER_TOKEN or --token-file)")
    parser.add_argument("--token-file", default=os.environ.get("MANAGER_TOKEN_FILE", ""))
    parser.add_argument("--max-clients", type=int, default=int(os.environ.get("MANAGER_MAX_CLIENTS", "2")))
    parser.add_argument("--port-range", default=os.environ.get("MANAGER_PORT_RANGE", "18800-18809"))
    parser.add_argument(
        "--root",
        default=os.environ.get("MANAGER_ROOT", str(Path(__file__).resolve().parent.parent / "connector")),
    )
    parser.add_argument("--instances", default=os.environ.get("MANAGER_INSTANCES", ""))
    parser.add_argument("--memory", default=os.environ.get("MANAGER_MEMORY", "2G"))
    parser.add_argument("--join-timeout", type=float, default=float(os.environ.get("MANAGER_JOIN_TIMEOUT", "120")))
    parser.add_argument("--allow-private", action="store_true", default=os.environ.get("MANAGER_ALLOW_PRIVATE", "0") == "1")
    parser.add_argument("--display", default=os.environ.get("MANAGER_DISPLAY", os.environ.get("DISPLAY", ":99")))
    parser.add_argument(
        "--launcher",
        default=os.environ.get(
            "MANAGER_LAUNCHER", f"{sys.executable} {Path(__file__).resolve().parent / 'launch_fabric.py'}"
        ),
    )
    parser.add_argument("--once", action="store_true", help="run one health tick and exit (tests)")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    token = resolve_token(args)
    if not token:
        print("MANAGER_TOKEN is required (env, --token or --token-file)", file=sys.stderr)
        return 2
    manager = Manager(args)
    if args.once:
        manager.tick()
        return 0
    thread = threading.Thread(target=manager.health_loop, name="health", daemon=True)
    thread.start()
    Handler.manager = manager
    Handler.token = token
    httpd = ThreadingHTTPServer((args.bind, args.port), Handler)
    httpd.daemon_threads = True

    def _shutdown(signum, frame):  # noqa: ARG001
        print(f"signal {signum}: stopping clients", flush=True)
        manager.shutdown()
        threading.Thread(target=httpd.shutdown, daemon=True).start()

    signal.signal(signal.SIGTERM, _shutdown)
    signal.signal(signal.SIGINT, _shutdown)
    print(f"client-manager {VERSION} on {args.bind}:{args.port}, clients<={args.max_clients}", flush=True)
    try:
        httpd.serve_forever(poll_interval=0.5)
    finally:
        manager.shutdown()
        httpd.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
