#!/usr/bin/env python3
"""Write whitelist.json / ops.json with OFFLINE-mode UUIDs for the docker server.

The itzg image resolves WHITELIST names against Mojang/PlayerDB, which fails for
bot names without an account (``headlessbot``) and yields the wrong (online)
UUID for offline-mode servers. Offline UUIDs are deterministic:
``UUID.nameUUIDFromBytes("OfflinePlayer:" + name)`` - computed here.

Names come from AIBRAIN_WHITELIST / AIBRAIN_OPS (env or .env). If the server is
running, ``whitelist reload`` is sent over RCON.

    python3 scripts/offline_users.py              # uses .env
    python3 scripts/offline_users.py --add Steve  # one-off extra name (persistent: edit .env)

ops.json is only read at server start: `docker compose restart mc` after changing AIBRAIN_OPS.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def offline_uuid(name: str) -> str:
    digest = bytearray(hashlib.md5(f"OfflinePlayer:{name}".encode("utf-8")).digest())
    digest[6] = (digest[6] & 0x0F) | 0x30  # version 3
    digest[8] = (digest[8] & 0x3F) | 0x80  # IETF variant
    return str(uuid.UUID(bytes=bytes(digest)))


def load_env(path: Path) -> dict[str, str]:
    env: dict[str, str] = {}
    if path.exists():
        for line in path.read_text().splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, value = line.split("=", 1)
                env[key.strip()] = value.strip().strip('"').strip("'")
    env.update({k: v for k, v in os.environ.items() if k.startswith("AIBRAIN_")})
    return env


def names(raw: str) -> list[str]:
    return [n.strip() for n in raw.replace(";", ",").split(",") if n.strip()]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--data", default=str(ROOT / "docker" / "mc-data"))
    parser.add_argument("--add", action="append", default=[], help="extra whitelist name")
    args = parser.parse_args()

    env = load_env(ROOT / ".env")
    white = names(env.get("AIBRAIN_WHITELIST", "AIBrain,headlessbot")) + args.add
    ops = names(env.get("AIBRAIN_OPS", ""))
    white += [o for o in ops if o not in white]

    data = Path(args.data)
    data.mkdir(parents=True, exist_ok=True)
    whitelist = [{"uuid": offline_uuid(n), "name": n} for n in dict.fromkeys(white)]
    oplist = [{"uuid": offline_uuid(n), "name": n, "level": 4, "bypassesPlayerLimit": False} for n in ops]
    (data / "whitelist.json").write_text(json.dumps(whitelist, indent=2) + "\n")
    (data / "ops.json").write_text(json.dumps(oplist, indent=2) + "\n")
    print(f"whitelist: {', '.join(e['name'] for e in whitelist)}")
    print(f"ops: {', '.join(ops) or '-'}")

    password = env.get("AIBRAIN_RCON_PASSWORD")
    if password:
        sys.path.insert(0, str(ROOT / "scripts"))
        import rcon  # noqa: PLC0415

        port = int(env.get("AIBRAIN_RCON_PORT", "25576"))
        try:
            print(f"rcon whitelist reload: {rcon.run('127.0.0.1', port, password, 'whitelist reload').strip() or 'ok'}")
        except Exception as exc:  # noqa: BLE001 - server may simply be down
            print(f"rcon whitelist reload: skipped ({exc.__class__.__name__})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
