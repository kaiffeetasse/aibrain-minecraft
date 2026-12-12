#!/usr/bin/env python3
"""Talk to a headless Minecraft client through the AIBrain connector API.

Examples:
    connector_cli.py state
    connector_cli.py chat "hello"
    connector_cli.py move 104 64 -30
    connector_cli.py mine 104 63 -30
    connector_cli.py place 104 64 -29
    connector_cli.py stop
"""
from __future__ import annotations

import argparse
import json
import sys
import urllib.parse
import urllib.request

DEFAULT_PORT = 18799  # F-094: identisch mit allen anderen Skripten (Mod: connector.port)


def call(port: int, path: str, **params: str) -> dict:
    query = urllib.parse.urlencode(params) if params else ""
    url = f"http://127.0.0.1:{port}{path}" + (f"?{query}" if query else "")
    # Never route localhost through a proxy.
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(url, timeout=10) as response:
        body = response.read().decode("utf-8", "replace")
    try:
        return json.loads(body)
    except json.JSONDecodeError:
        return {"raw": body}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("state")
    sub.add_parser("stop")
    chat = sub.add_parser("chat")
    chat.add_argument("text")
    move = sub.add_parser("move")
    move.add_argument("x", type=float)
    move.add_argument("y", type=float)
    move.add_argument("z", type=float)
    mine = sub.add_parser("mine")
    mine.add_argument("x", type=int)
    mine.add_argument("y", type=int)
    mine.add_argument("z", type=int)
    place = sub.add_parser("place")
    place.add_argument("x", type=float)
    place.add_argument("y", type=float)
    place.add_argument("z", type=float)
    args = parser.parse_args()

    if args.command == "state":
        result = call(args.port, "/state")
    elif args.command == "stop":
        result = call(args.port, "/stop")
    elif args.command == "chat":
        result = call(args.port, "/chat", text=args.text)
    elif args.command == "move":
        result = call(args.port, "/move", x=str(args.x), y=str(args.y), z=str(args.z))
    elif args.command == "mine":
        result = call(args.port, "/mine", x=str(args.x), y=str(args.y), z=str(args.z))
    else:
        result = call(args.port, "/place", x=str(args.x), y=str(args.y), z=str(args.z))

    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
