#!/usr/bin/env python3
"""Schnelle Geländesonde per RCON: oberste feste Blockhöhe je Säule (batch, eine Verbindung)."""
from __future__ import annotations
import os, socket, struct, sys

def _pack(rid, ptype, payload):
    body = struct.pack("<ii", rid, ptype) + payload.encode() + b"\x00\x00"
    return struct.pack("<i", len(body)) + body

def _recv(sock):
    raw = sock.recv(4)
    (length,) = struct.unpack("<i", raw)
    data = b""
    while len(data) < length:
        data += sock.recv(length - len(data))
    rid, ptype = struct.unpack("<ii", data[:8])
    return rid, ptype, data[8:-2].decode("utf-8", "replace")

def main():
    env = dict(l.split("=", 1) for l in open(os.path.expanduser("~/.secrets/aibrain-mc.env")).read().splitlines() if "=" in l)
    host, port, pw = env["AIBRAIN_MC_RCON_HOST"], int(env["AIBRAIN_MC_RCON_PORT"]), env["AIBRAIN_MC_RCON_PASSWORD"]
    x0, x1 = int(sys.argv[1]), int(sys.argv[2])
    z0, z1 = int(sys.argv[3]), int(sys.argv[4])
    ytop = int(sys.argv[5]) if len(sys.argv) > 5 else 70
    ybot = int(sys.argv[6]) if len(sys.argv) > 6 else 50
    with socket.create_connection((host, port), timeout=20) as sock:
        sock.settimeout(20)
        sock.sendall(_pack(1, 3, pw))
        _recv(sock)
        rid = 10
        for z in range(z0, z1 + 1):
            row = []
            for x in range(x0, x1 + 1):
                top = "-"
                for y in range(ytop, ybot - 1, -1):
                    sock.sendall(_pack(rid, 2, f"execute if block {x} {y} {z} minecraft:air"))
                    rid += 1
                    _, _, out = _recv(sock)
                    if "Test failed" in out:
                        sock.sendall(_pack(rid, 2, f"data get block {x} {y} {z}"))
                        rid += 1
                        _, _, b = _recv(sock)
                        top = f"{y}:{b.split('has the following block data')[-1][:40].strip()}"
                        break
                row.append(f"x{x}={top}")
            print(f"z{z}: " + " | ".join(row))

if __name__ == "__main__":
    main()
