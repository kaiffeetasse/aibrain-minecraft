#!/usr/bin/env python3
"""Exactly one process per test server — on Linux *and* macOS (OPS-6).

Why not the old pid file: ``lab.py::acquire_run_lock()`` decided a lock was
stale by looking at ``/proc/<pid>``. macOS has no ``/proc``, so every lock
counted as stale there and was deleted — on the Mac there was effectively no
lock. Worse, a pid can be reused, and ``survival_test.py``/``tame_test.py``/
``blaze_test.py`` never took the lock at all although they drive the same
server (lab.py sets ``difficulty``/``time set`` while a survival test runs).

``fcntl.flock`` fixes both: the kernel owns the lock, releases it when the
process ends — including ``kill -9`` — and it exists on Linux and macOS. The
lock lives *next to the server data* (not in the git checkout), because the
server is the shared resource. A process never deletes the file (unlinking a
flock file is a classic race: a second process can create a fresh inode while
a third still holds the old one); it truncates it on release instead.

If the server directory sits on a filesystem without flock (some network or
FUSE mounts), the lock falls back to ``<repo>/.local/locks/<sha1>.lock``. That
still serialises every process on this machine, which is all that is needed:
one server is only ever driven from one machine.

CLI (diagnostics):
  python3 scripts/serverlock.py            # who holds the lock, if anyone
  python3 scripts/serverlock.py --hold 5   # hold it for 5 s (manual probing)
"""
from __future__ import annotations

import argparse
import errno
import fcntl
import hashlib
import json
import os
import socket
import sys
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator

ROOT = Path(__file__).resolve().parent.parent
LOCK_NAME = "aibrain-lab.lock"
# Errnos that mean "this filesystem cannot flock" rather than "already locked".
_NO_FLOCK = {errno.ENOLCK, errno.EOPNOTSUPP, getattr(errno, "ENOTSUP", errno.EOPNOTSUPP),
             errno.EINVAL}


class ServerBusy(RuntimeError):
    """Another process holds the server lock."""

    def __init__(self, info: dict | None, server_dir: Path):
        self.holder = info or {}
        self.message = (
            f"server busy: {self.holder.get('purpose', '?')} "
            f"(pid {self.holder.get('pid', '?')}, seit {self.holder.get('started', '?')}, "
            f"host {self.holder.get('host', '?')})"
        )
        super().__init__(f"{self.message} — {server_dir}")


def _default_server_dir() -> Path:
    from mcenv import server_dir

    return server_dir()


def _lock_path(server_dir: Path) -> Path:
    """Lock file inside the server directory, or a per-machine fallback."""
    try:
        server_dir.mkdir(parents=True, exist_ok=True)
        path = server_dir / LOCK_NAME
        # Creating it once is enough; proves the directory is writable.
        os.close(os.open(path, os.O_CREAT | os.O_RDWR, 0o644))
        return path
    except OSError:
        fallback = ROOT / ".local" / "locks"
        fallback.mkdir(parents=True, exist_ok=True)
        digest = hashlib.sha1(str(Path(server_dir).resolve()).encode()).hexdigest()[:16]
        return fallback / f"{digest}.lock"


def _fallback_path(server_dir: Path) -> Path:
    fallback = ROOT / ".local" / "locks"
    fallback.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha1(str(Path(server_dir).resolve()).encode()).hexdigest()[:16]
    return fallback / f"{digest}.lock"


def _try_lock(handle, blocking_wait: float) -> None:
    """flock with an optional bounded wait. Raises BlockingIOError/OSError."""
    if blocking_wait <= 0:
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        return
    deadline = time.monotonic() + blocking_wait
    while True:
        try:
            fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            return
        except BlockingIOError:
            if time.monotonic() >= deadline:
                raise
            time.sleep(0.2)


def _read_info(handle) -> dict | None:
    try:
        handle.seek(0)
        raw = handle.read()
    except OSError:
        return None
    for line in reversed(raw.splitlines()):
        line = line.strip()
        if not line:
            continue
        try:
            data = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(data, dict):
            return data
    return None


@contextmanager
def server_lock(purpose: str, server_dir: Path | None = None,
                wait: float = 0.0) -> Iterator[dict]:
    """Hold the lock of one test server for the duration of the block.

    ``purpose`` shows up in the error of the next process (e.g. ``survival``,
    ``lab:wood-to-sword``). ``wait`` > 0 retries for that many seconds before
    raising :class:`ServerBusy`. The lock is freed by the kernel when the
    process ends, so a crashed run leaves nothing to clean up by hand.
    """
    directory = Path(server_dir) if server_dir is not None else _default_server_dir()
    path = _lock_path(directory)
    handle = open(path, "a+", encoding="utf-8")
    try:
        try:
            _try_lock(handle, wait)
        except BlockingIOError:
            raise ServerBusy(_read_info(handle), directory) from None
        except OSError as error:
            if error.errno not in _NO_FLOCK:
                raise
            # No flock on this filesystem: serialise per machine instead.
            handle.close()
            path = _fallback_path(directory)
            handle = open(path, "a+", encoding="utf-8")
            try:
                _try_lock(handle, wait)
            except BlockingIOError:
                raise ServerBusy(_read_info(handle), directory) from None
        info = {
            "pid": os.getpid(),
            "host": socket.gethostname(),
            "purpose": purpose,
            "started": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "server_dir": str(directory),
            "lock_path": str(path),
        }
        handle.seek(0)
        handle.truncate()
        handle.write(json.dumps(info, ensure_ascii=False) + "\n")
        handle.flush()
        os.fsync(handle.fileno())
        try:
            yield info
        finally:
            # Truncate while still holding the lock: no stale holder is visible.
            try:
                handle.seek(0)
                handle.truncate()
                handle.flush()
            except OSError:
                pass
            fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
    finally:
        handle.close()


def holder(server_dir: Path | None = None) -> dict | None:
    """Return the current holder's info, or None if the server is free."""
    directory = Path(server_dir) if server_dir is not None else _default_server_dir()
    # Do not create files while merely looking: a diagnostics call stays read-only.
    candidates = [directory / LOCK_NAME, _fallback_path(directory)]
    path = next((item for item in candidates if item.exists()), None)
    if path is None:
        return None
    with open(path, "r+", encoding="utf-8") as handle:
        try:
            fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return _read_info(handle) or {"purpose": "?", "pid": "?", "host": "?"}
        except OSError as error:
            if error.errno in _NO_FLOCK:
                return {"purpose": "?", "pid": "?", "host": "?", "note": "flock unsupported"}
            raise
        fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
        return None


def main() -> int:
    parser = argparse.ArgumentParser(description="Inspect or hold the test-server lock")
    parser.add_argument("--hold", type=float, default=0.0, metavar="SECONDS",
                        help="hold the lock for this long (manual probing)")
    parser.add_argument("--server-dir", type=Path, default=None)
    parser.add_argument("--purpose", default="probe")
    args = parser.parse_args()

    if args.hold > 0:
        try:
            with server_lock(args.purpose, args.server_dir):
                print(f"holding {args.purpose} for {args.hold:g}s (pid {os.getpid()})")
                time.sleep(args.hold)
        except ServerBusy as busy:
            print(busy.message, file=sys.stderr)
            return 3
        return 0

    info = holder(args.server_dir)
    if info is None:
        print("free")
        return 0
    print(info.get("purpose", "?"), f"(pid {info.get('pid', '?')}, seit "
          f"{info.get('started', '?')}, host {info.get('host', '?')})")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
