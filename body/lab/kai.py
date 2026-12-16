"""Ein Spieler ohne Client: meldet sich auf dem Testserver an, steht herum, chattet und fluestert.

Nur fuer den eigenen Testserver 1.21.1 (Protokoll 767, ohne Anmeldung). Was er hoert, steht in heard.
"""
from __future__ import annotations

import socket
import struct
import threading
import time
import uuid
import zlib

PROTOCOL = 767


def varint(value: int) -> bytes:
    out = b""
    value &= 0xFFFFFFFF
    while True:
        part, value = value & 0x7F, value >> 7
        out += bytes([part | (0x80 if value else 0)])
        if not value:
            return out


def text(value: str) -> bytes:
    raw = value.encode()
    return varint(len(raw)) + raw


def read_varint(data: bytes, at: int = 0) -> tuple[int, int]:
    value = shift = 0
    while True:
        part = data[at]
        value |= (part & 0x7F) << shift
        at, shift = at + 1, shift + 7
        if not part & 0x80:
            return value, at


class Player:
    def __init__(self, name: str, port: int) -> None:
        self.name, self.heard, self.problem = name, [], ""
        self.compress, self.phase, self.ready = -1, "login", threading.Event()
        self.lock = threading.Lock()
        self.sock = socket.create_connection(("127.0.0.1", port), timeout=30)
        self.reader = self.sock.makefile("rb")
        self._send(0x00, varint(PROTOCOL) + text("127.0.0.1") + struct.pack(">H", port) + varint(2))
        self._send(0x00, text(name) + uuid.uuid4().bytes)
        threading.Thread(target=self._listen, daemon=True).start()
        if not self.ready.wait(30):
            raise RuntimeError(f"{name} kommt nicht auf den Server: {self.problem or 'keine Antwort'}")

    def __enter__(self) -> Player:
        return self

    def __exit__(self, *_error) -> None:
        self.phase = "closed"
        self.sock.close()

    def say(self, message: str) -> None:
        self._send(0x06, text(message) + self._stamp() + b"\0" + self._seen())

    def whisper(self, to: str, message: str) -> None:
        # "signed command" ohne Unterschrift, wie ein Client ohne Anmeldung. Der unsignierte Befehl kommt beim
        # Empfaenger als Systemzeile ohne Absender an.
        self._send(0x05, text(f"msg {to} {message}") + self._stamp() + varint(0) + self._seen())

    def wait_for(self, part: str, seconds: float = 10, after: int = 0) -> bool:
        end = time.time() + seconds
        while time.time() < end:
            if any(part in line for line in self.heard[after:]):
                return True
            time.sleep(0.05)
        return False

    @staticmethod
    def _stamp() -> bytes:
        return struct.pack(">qq", int(time.time() * 1000), 0)

    @staticmethod
    def _seen() -> bytes:
        return varint(0) + b"\0\0\0"

    def _send(self, kind: int, data: bytes = b"") -> None:
        packet = varint(kind) + data
        if self.compress >= 0:
            packet = varint(0) + packet if len(packet) < self.compress else varint(len(packet)) + zlib.compress(packet)
        with self.lock:
            self.sock.sendall(varint(len(packet)) + packet)

    def _packet(self) -> tuple[int, bytes]:
        size = shift = 0
        while True:
            part = self.reader.read(1)
            if not part:
                raise EOFError
            size |= (part[0] & 0x7F) << shift
            shift += 7
            if not part[0] & 0x80:
                break
        data = self.reader.read(size)
        if self.compress >= 0:
            full, at = read_varint(data)
            data = zlib.decompress(data[at:]) if full else data[at:]
        kind, at = read_varint(data)
        return kind, data[at:]

    def _listen(self) -> None:
        try:
            while True:
                getattr(self, "_" + self.phase)(*self._packet())
        except (OSError, EOFError, AttributeError, ValueError) as error:
            if self.phase != "closed":
                self.problem = self.problem or repr(error)

    def _login(self, kind: int, data: bytes) -> None:
        if kind == 0x00:
            self.problem = data.decode(errors="replace")
        elif kind == 0x03:
            self.compress = read_varint(data)[0]
        elif kind == 0x02:
            self._send(0x03)
            self.phase = "config"
            self._send(0x00, text("de_de") + b"\x04" + varint(0) + b"\1\x7f" + varint(1) + b"\0\1")

    def _config(self, kind: int, data: bytes) -> None:
        if kind == 0x02:
            self.problem = data.decode(errors="replace")
        elif kind == 0x03:
            self._send(0x03)
            self.phase = "play"
        elif kind == 0x04:
            self._send(0x04, data)
        elif kind == 0x05:
            self._send(0x05, data)
        elif kind == 0x0E:
            self._send(0x07, varint(0))

    def _play(self, kind: int, data: bytes) -> None:
        if kind == 0x26:
            self._send(0x18, data)
        elif kind == 0x0C:
            self._send(0x08, struct.pack(">f", 20.0))
        elif kind == 0x40:  # Position: bestaetigen, sonst wartet der Server
            self._send(0x00, data[33:])
            self.ready.set()
        elif kind in (0x39, 0x6C, 0x1E):
            self.heard.append(data.decode(errors="replace"))
        elif kind == 0x1D:
            self.problem = data.decode(errors="replace")
