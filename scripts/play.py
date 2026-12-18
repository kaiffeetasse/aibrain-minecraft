#!/usr/bin/env python3
"""Invites Blockmate to a server: starts Minecraft, the brain and the UI. Ctrl+C stops everything.

  cd body && ./gradlew labCommands                                              # once, and after each change to the mod
  python3 scripts/play.py --server 192.0.2.5 --owner Kai                       # server without authentication (online-mode=false)
  python3 scripts/play.py --server mc.example --owner Kai --account ~/.secrets/blockmate-account.json

The server needs Minecraft 1.21.1, no mods. Afterwards: http://127.0.0.1:8421, or in game
"/msg Blockmate hol mir 64 Holz". The account file is written by scripts/ms_login.py. Expose on the home network:
--web 0.0.0.0:8421 and set BLOCKMATE_WEB_TOKEN.
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "brain"))
import blockmate  # noqa: E402
from game import client  # noqa: E402,F401  getestet in test_play.py

ORDNER = REPO / "body/run/play"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--server", required=True, help="address, optionally with :port")
    parser.add_argument("--owner", required=True, action="append", help="player allowed to give orders (repeatable)")
    parser.add_argument("--name", default="Blockmate", help="bot name without an account")
    parser.add_argument("--account", type=Path, help="account file for servers with authentication")
    parser.add_argument("--web", default="127.0.0.1:8421", help="UI address")
    args = parser.parse_args()
    os.environ.update({"BLOCKMATE_JOIN": args.server, "BLOCKMATE_OWNERS": ",".join(args.owner), "BLOCKMATE_WEB": args.web,
                       "BLOCKMATE_NAME": args.name, "BLOCKMATE_FOLDER": str(ORDNER)})
    if args.account:
        os.environ["BLOCKMATE_ACCOUNT"] = str(args.account.expanduser())
    return blockmate.main()


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        raise SystemExit(0)
