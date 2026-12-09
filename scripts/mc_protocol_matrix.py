#!/usr/bin/env python3
"""Prüft, welche Client-Protokolle der Server akzeptiert (nach jedem Deploy).

Beispiel:
  python3 scripts/mc_protocol_matrix.py --host mc.kai.gg --port 25565
  python3 scripts/mc_protocol_matrix.py --protos 778,777,769
Ausgabe: pro Protokoll „accepted" (Encryption Request) oder „rejected" (Disconnect-Text).
Exit 0 = mindestens das neueste Protokoll wird akzeptiert, 1 = gar keins.
"""

from __future__ import annotations

import argparse
import socket
import struct
import sys
import uuid

KNOWN = {
    778: "26.4",
    777: "26.3",
    776: "26.2",
    775: "26.1",
    774: "1.21.9",
    773: "1.21.8",
    772: "1.21.7",
    771: "1.21.6",
    770: "1.21.5",
    769: "1.21.4",
}


def varint(value: int) -> bytes:
    out = b""
    while True:
        byte = value & 0x7F
        value >>= 7
        out += bytes([byte | 0x80]) if value else bytes([byte])
        if not value:
            return out


def packet(packet_id: int, payload: bytes) -> bytes:
    body = varint(packet_id) + payload
    return varint(len(body)) + body


def string(text: str) -> bytes:
    raw = text.encode()
    return varint(len(raw)) + raw


def read_varint(buffer: bytes, index: int = 0) -> tuple[int, int]:
    value = 0
    shift = 0
    while True:
        byte = buffer[index]
        index += 1
        value |= (byte & 0x7F) << shift
        shift += 7
        if not byte & 0x80:
            return value, index


def probe(host: str, port: int, protocol: int, timeout: float = 8.0) -> tuple[bool, str]:
    try:
        sock = socket.create_connection((host, port), timeout=timeout)
    except OSError as error:
        return False, f"keine Verbindung: {error}"
    try:
        sock.sendall(packet(0, varint(protocol) + string(host) + struct.pack(">H", port) + varint(2)))
        # Login Start seit 1.20.2: Name + UUID
        sock.sendall(packet(0, string("MatrixProbe") + uuid.uuid4().bytes))
        data = sock.recv(512)
        _, index = read_varint(data)
        packet_id, index = read_varint(data, index)
        if packet_id == 1:
            return True, "accepted (Encryption Request)"
        if packet_id == 0:
            length, start = read_varint(data, index)
            return False, "rejected: " + data[start : start + length].decode(errors="replace")[:110]
        return False, f"unerwartetes Paket {hex(packet_id)}"
    except OSError as error:
        return False, f"Fehler: {error}"
    finally:
        sock.close()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="mc.kai.gg")
    parser.add_argument("--port", type=int, default=25565)
    parser.add_argument("--protos", default="778,777,774,769", help="kommagetrennte Protokollnummern")
    args = parser.parse_args()

    protocols = [int(value) for value in args.protos.split(",") if value.strip()]
    accepted = 0
    for protocol in protocols:
        ok, detail = probe(args.host, args.port, protocol)
        label = KNOWN.get(protocol, f"proto {protocol}")
        print(f"{protocol:>4} {label:<8} {'OK  ' if ok else 'ABW '} {detail}")
        accepted += 1 if ok else 0
    print(f"\n{accepted}/{len(protocols)} Protokolle akzeptiert")
    return 0 if accepted else 1


if __name__ == "__main__":
    sys.exit(main())
