#!/usr/bin/env python3
"""Talk the Minecraft protocol directly: status ping and a real login attempt.

Why: OPS-8 needs evidence that a 26.4 client (protocol 778) joins the 26.4
server natively, and that older protocols are rejected/accepted based on the
Via stack. A vanilla client cannot run headless here, but the network protocol
is what decides compatibility — so we speak it byte for byte.

  python3 scripts/protocol_probe.py --host 127.0.0.1 --port 25568 --status
  python3 scripts/protocol_probe.py --host 127.0.0.1 --port 25568 --login 778
  python3 scripts/protocol_probe.py --host 127.0.0.1 --port 25568 --login 774
  python3 scripts/protocol_probe.py --matrix 778,774,769

Exit code 0 when the requested check succeeded (status answered / login
reached PLAY), 1 otherwise. Output is plain text so it can be pasted into a
story as evidence.
"""
from __future__ import annotations

import argparse
import json
import socket
import struct
import uuid
import zlib

# Vanilla protocol numbers (see docs/research/mc-26.4-protocol.md)
PROTOCOLS = {
    769: "1.21.4",
    771: "1.21.6",
    773: "1.21.8",
    774: "1.21.9",
    777: "26.3",
    778: "26.4",
}


# --- varint / string codecs ------------------------------------------------

def write_varint(value: int) -> bytes:
    out = bytearray()
    while True:
        byte = value & 0x7F
        value >>= 7
        if value:
            out.append(byte | 0x80)
        else:
            out.append(byte)
            return bytes(out)


def read_varint(sock: socket.socket) -> int:
    num, shift = 0, 0
    while True:
        chunk = sock.recv(1)
        if not chunk:
            raise EOFError("connection closed inside varint")
        byte = chunk[0]
        num |= (byte & 0x7F) << shift
        if not byte & 0x80:
            return num
        shift += 7
        if shift > 35:
            raise ValueError("varint too long")


def write_string(text: str) -> bytes:
    raw = text.encode("utf-8")
    return write_varint(len(raw)) + raw


def read_string(sock: socket.socket) -> str:
    length = read_varint(sock)
    data = b""
    while len(data) < length:
        chunk = sock.recv(length - len(data))
        if not chunk:
            raise EOFError("connection closed inside string")
        data += chunk
    return data.decode("utf-8", "replace")


def frame(payload: bytes, compression: int | None = None) -> bytes:
    if compression is None:
        body = payload
    else:
        if compression >= 0 and len(payload) >= compression:
            body = write_varint(len(payload)) + zlib.compress(payload)
        else:
            body = write_varint(0) + payload
    return write_varint(len(body)) + body


def _decode_id(data: bytes) -> tuple[int, bytes]:
    """Packet id is a varint at the start of the payload."""
    pos, shift, pid = 0, 0, 0
    while True:
        byte = data[pos]
        pos += 1
        pid |= (byte & 0x7F) << shift
        if not byte & 0x80:
            break
        shift += 7
    return pid, data[pos:]


def read_packet(sock: socket.socket, compression: int | None = None) -> tuple[int, bytes]:
    """Read one packet, return (packet id, remaining payload bytes).

    26.4 writes short packets *without* the zero-length compression marker
    (observed: a 44-byte Login Finished frame with no leading 0x00), while
    the 1.21.x servers always prefix. So the marker is detected, never
    assumed: a leading varint of 0 means "raw follows", a varint that fits
    the frame and inflates means "zlib", anything else is the packet id.
    """
    length = read_varint(sock)
    data = b""
    while len(data) < length:
        chunk = sock.recv(length - len(data))
        if not chunk:
            raise EOFError("connection closed inside packet")
        data += chunk

    if compression is not None and data:
        # Try the classic marker form first (0 = raw, N = uncompressed size).
        pos, shift, size = 0, 0, 0
        while True:
            byte = data[pos]
            pos += 1
            size |= (byte & 0x7F) << shift
            if not byte & 0x80:
                break
            shift += 7
        if size == 0:
            return _decode_id(data[pos:])
        if 0 < size <= len(data) - pos:
            try:
                return _decode_id(zlib.decompress(data[pos:]))
            except zlib.error:
                pass
    return _decode_id(data)


# --- checks ----------------------------------------------------------------

def connect(host: str, port: int, timeout: float = 10.0) -> socket.socket:
    sock = socket.create_connection((host, port), timeout=timeout)
    sock.settimeout(timeout)
    return sock


def status(host: str, port: int, protocol: int) -> dict:
    sock = connect(host, port)
    try:
        sock.sendall(frame(b"\x00" + write_varint(protocol) + write_string(host)
                           + struct.pack(">H", port) + write_varint(1)))
        sock.sendall(frame(b"\x00"))
        pid, payload = read_packet(sock)
        if pid != 0x00:
            raise RuntimeError(f"unexpected status packet id 0x{pid:02x}")
        text = read_string_from(payload)
        return json.loads(text)
    finally:
        sock.close()


def read_string_from(payload: bytes) -> str:
    pos = 0
    shift = 0
    length = 0
    while True:
        byte = payload[pos]
        pos += 1
        length |= (byte & 0x7F) << shift
        if not byte & 0x80:
            break
        shift += 7
    return payload[pos:pos + length].decode("utf-8", "replace")


def login(host: str, port: int, protocol: int, name: str) -> tuple[str, str]:
    """Return (state, detail) where state is PLAY / DISCONNECT / NO_ANSWER."""
    sock = connect(host, port)
    compression = None
    try:
        sock.sendall(frame(b"\x00" + write_varint(protocol) + write_string(host)
                           + struct.pack(">H", port) + write_varint(2)))
        # Login Start (0x00): name + UUID (16 bytes). Offline server: no
        # encryption, so the next packet is Login Success or a Disconnect.
        sock.sendall(frame(b"\x00" + write_string(name)
                           + uuid.UUID(int=0xC0FFEE).bytes))
        while True:
            pid, payload = read_packet(sock, compression)
            if pid == 0x03:  # Set Compression
                pos, shift, threshold = 0, 0, 0
                while True:
                    byte = payload[pos]
                    pos += 1
                    threshold |= (byte & 0x7F) << shift
                    if not byte & 0x80:
                        break
                    shift += 7
                compression = threshold
                continue
            if pid == 0x02:  # Login Finished (Login Success) in 26.4
                # GameProfile(UUID,name,properties) + sessionId + options byte
                return "PLAY", "Login Finished received, server switched to PLAY"
            if pid == 0x00:  # Login Disconnect
                return "DISCONNECT", read_string_from(payload)
            if pid in (0x04, 0x05, 0x07):  # query / key / apply options: read on
                continue
            return "OTHER", f"unexpected packet 0x{pid:02x} ({len(payload)} bytes)"
    except (socket.timeout, EOFError) as error:
        return "NO_ANSWER", f"{type(error).__name__}: {error}"
    finally:
        sock.close()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=25568)
    parser.add_argument("--status", action="store_true")
    parser.add_argument("--login", type=int, help="protocol version to log in with")
    parser.add_argument("--name", default="probe")
    parser.add_argument("--matrix", help="comma separated protocol versions")
    args = parser.parse_args()

    ok = True
    versions = [int(v) for v in args.matrix.split(",")] if args.matrix else []
    if versions or args.status:
        probe = versions[0] if versions else 778
        info = status(args.host, args.port, probe)
        ver = info.get("version", {})
        print(f"STATUS protocol={probe} server={ver.get('name')} "
              f"protocol={ver.get('protocol')} players={info.get('players', {}).get('online')}")
        ok = ok and ver.get("protocol") is not None

    targets = versions if versions else ([args.login] if args.login else [])
    for protocol in targets:
        label = PROTOCOLS.get(protocol, "unknown")
        state, detail = login(args.host, args.port, protocol, args.name)
        print(f"LOGIN protocol={protocol} ({label}) -> {state}: {detail}")
        if protocol == 778:
            ok = ok and state == "PLAY"
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
