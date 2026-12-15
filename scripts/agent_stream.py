#!/usr/bin/env python3
"""MJPEG-Livestream des Fabric-Clients (Xvfb-Fenster) fuer die Web-Konsole.

Gibt fortlaufend `--frame`-Teile mit JPEG-Bildern auf stdout aus
(`multipart/x-mixed-replace`). Der Web-Prozess reicht den Strom an den Browser
durch. Aufgenommen wird per `xwd` + Pillow — kein X-Client in Node, kein
Videoencoder. Display und Fenster werden ueber /proc bzw. `xwininfo` gesucht,
damit ein Client-Neustart nicht hart verdrahtet ist.
"""
from __future__ import annotations

import io
import os
import re
import struct
import subprocess
import sys
import time
from pathlib import Path

from PIL import Image

DISPLAY_RE = re.compile(r":\d+$")
WINDOW_RE = re.compile(r"^\s*(0x[0-9a-f]+)\s", re.IGNORECASE)


def find_display() -> str | None:
    override = os.environ.get("AIBRAIN_STREAM_DISPLAY")
    if override:
        return override
    preferred = os.environ.get("AIBRAIN_CLIENT_PORT") or ""
    found: list[tuple[str, str]] = []
    # Am sichersten: der Java-Client mit einem Connector-Port kennt sein Display
    # in /proc/<pid>/environ — auf dem Host laufen mehrere Xvfb (auch alte).
    # Bei mehreren Clients (z. B. auf einem anderen Server) zählt der Port.
    for proc in Path("/proc").iterdir():
        if not proc.name.isdigit():
            continue
        try:
            cmdline = (proc / "cmdline").read_bytes()
            match = re.search(rb"-Dconnector\.port=(\d+)", cmdline)
            if not match:
                continue
            environ = (proc / "environ").read_bytes().split(b"\0")
        except OSError:
            continue
        port = match.group(1).decode()
        for entry in environ:
            if entry.startswith(b"DISPLAY="):
                display = entry[8:].decode(errors="ignore").strip()
                if DISPLAY_RE.fullmatch(display):
                    if preferred and port == preferred:
                        return display
                    found.append((port, display))
                break
    if found:
        return found[0][1]
    return None


def find_window(display: str) -> str | None:
    try:
        result = subprocess.run(
            ["xwininfo", "-root", "-tree", "-display", display],
            capture_output=True,
            text=True,
            timeout=3,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    for line in result.stdout.splitlines():
        if '"Minecraft' not in line or "RenderPearl" in line or "Hidden" in line:
            continue
        match = WINDOW_RE.match(line)
        if match:
            return match.group(1)
    return None


def grab(display: str, window: str | None) -> bytes | None:
    cmd = ["xwd", "-silent"]
    if window:
        cmd += ["-id", window]
    else:
        cmd += ["-root"]
    cmd += ["-display", display]
    try:
        result = subprocess.run(cmd, capture_output=True, timeout=3)
    except (OSError, subprocess.SubprocessError):
        return None
    if result.returncode != 0 or len(result.stdout) < 100:
        return None
    return result.stdout


def to_jpeg(data: bytes, quality: int = 68) -> bytes | None:
    header = struct.unpack(">25I", data[:100])
    file_header_size = header[0]
    width, height = header[4], header[5]
    byte_order = header[7]
    bits_per_pixel = header[11]
    bytes_per_line = header[12]
    ncolors = header[19]
    if width <= 0 or height <= 0 or width > 8192 or height > 8192:
        return None
    offset = file_header_size + ncolors * 12
    pixels = data[offset : offset + bytes_per_line * height]
    if len(pixels) < bytes_per_line * height:
        return None
    # Xvfb liefert LSBFirst (byte_order 0): Bytes im Speicher sind B,G,R,X.
    if bytes_per_line >= width * 4:
        raw_mode = "BGRX" if byte_order == 0 else "RGBX"
    elif bytes_per_line >= width * 3:
        raw_mode = "BGR" if byte_order == 0 else "RGB"
    else:
        return None
    try:
        image = Image.frombuffer("RGB", (width, height), pixels, "raw", raw_mode, bytes_per_line, 1)
        out = io.BytesIO()
        image.save(out, "JPEG", quality=quality)
        return out.getvalue()
    except Exception:
        return None


def main() -> int:
    fps = float(os.environ.get("AIBRAIN_STREAM_FPS") or 4)
    quality = int(os.environ.get("AIBRAIN_STREAM_QUALITY") or 68)
    delay = 1.0 / max(1.0, fps)
    out = sys.stdout.buffer
    display: str | None = None
    window: str | None = None
    while True:
        started = time.time()
        if not display:
            display = find_display()
        if display:
            window = find_window(display)
            raw = grab(display, window)
            if raw is None and window:
                window = None
                raw = grab(display, None)
            if raw is not None:
                jpeg = to_jpeg(raw, quality)
                if jpeg:
                    try:
                        out.write(b"--frame\r\nContent-Type: image/jpeg\r\nContent-Length: ")
                        out.write(str(len(jpeg)).encode())
                        out.write(b"\r\n\r\n")
                        out.write(jpeg)
                        out.write(b"\r\n")
                        out.flush()
                    except (BrokenPipeError, OSError):
                        return 0
        remaining = delay - (time.time() - started)
        if remaining > 0:
            time.sleep(remaining)


if __name__ == "__main__":
    raise SystemExit(main())
