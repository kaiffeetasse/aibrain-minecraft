#!/usr/bin/env python3
"""Minimal RCON client for the AIBrain live test harness (stdlib only)."""
from __future__ import annotations

import argparse
import os
import socket
import struct
import sys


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


def run(host: str, port: int, password: str, command: str, timeout: float = 10.0) -> str:
    with socket.create_connection((host, port), timeout=timeout) as sock:
        sock.settimeout(timeout)
        sock.sendall(_pack(1, 3, password))
        request_id, packet_type, _ = _recv(sock)
        if request_id == -1:
            raise PermissionError("RCON authentication failed")
        sock.sendall(_pack(2, 2, command))
        _, _, payload = _recv(sock)
        return payload


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("command")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=int(os.environ.get("AIBRAIN_RCON_PORT", "25575")))
    parser.add_argument("--password", default=os.environ.get("AIBRAIN_RCON_PASSWORD", "aibrain-test"))
    args = parser.parse_args()
    try:
        print(run(args.host, args.port, args.password, args.command))
    except Exception as exc:  # noqa: BLE001 - CLI should print a clean error
        print(f"RCON error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
