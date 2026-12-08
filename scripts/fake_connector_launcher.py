#!/usr/bin/env python3
"""Test double for launch_fabric.py: serves /state, optionally fails like a kick."""
from __future__ import annotations

import argparse
import json
import os
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--server", required=True)
    parser.add_argument("--username", required=True)
    parser.add_argument("--port", type=int, required=True)
    parser.add_argument("--game-dir", required=True)
    parser.add_argument("--root")
    parser.add_argument("--memory")
    parser.add_argument("--bind")
    parser.add_argument("--display")
    args, _ = parser.parse_known_args()
    mode = os.environ.get("FAKE_MODE", "online")
    game_dir = Path(args.game_dir)
    log = game_dir / "client.log"

    def write(line: str) -> None:
        with open(log, "a", encoding="utf-8") as handle:
            handle.write(line + "\n")

    write(f"[fake] starting {args.username} on {args.server}")
    (game_dir / "ready").write_text("1")
    if mode == "crash":
        write("[fake] boom")
        return 3
    if mode == "whitelist":
        write("[Render thread/INFO]: Disconnecting: You are not white-listed on this server!")
        time.sleep(30)
        return 0

    class State(BaseHTTPRequestHandler):
        def log_message(self, *a):  # silence
            pass

        def do_GET(self):  # noqa: N802
            if self.path.startswith(("/goto", "/mine", "/place", "/stop")):
                with open(Path(args.game_dir) / "actions.txt", "a", encoding="utf-8") as handle:
                    handle.write(self.path + "\n")
                payload = json.dumps({"ok": True}).encode()
                self.send_response(200)
                self.send_header("content-type", "application/json")
                self.send_header("content-length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
                return
            body = json.dumps(
                {
                    "inGame": mode == "online",
                    "name": args.username,
                    "pos": [10.5, 64.0, -3.25],
                    "health": 20.0,
                    "food": 20,
                    "dimension": "minecraft:overworld",
                    "onGround": True,
                    "path": 0,
                    "detail": "arrived",
                }
            ).encode()
            self.send_response(200)
            self.send_header("content-type", "application/json")
            self.send_header("content-length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    server = ThreadingHTTPServer(("127.0.0.1", args.port), State)
    server.daemon_threads = True
    try:
        server.serve_forever(poll_interval=0.2)
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
