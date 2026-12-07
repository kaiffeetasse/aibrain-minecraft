#!/usr/bin/env python3
"""Install the Fabric client for the connector without the Fabric GUI installer.

Writes exactly the layout scripts/launch_fabric.py expects:

    <root>/client/versions/fabric-loader-<loader>-<mc>/fabric-loader-<loader>-<mc>.json
    <root>/client/libraries/<maven path>      (Fabric loader + its libraries)
    <root>/client/mods/fabric-api-<ver>.jar
    <root>/client/mods/aibrain-connector-0.1.0.jar   (copied from --mod-jar)

Vanilla client, libraries and assets come from scripts/connector_spike.py.
Idempotent: existing files are kept.

    python3 scripts/connector_setup.py --root connector \\
        --mod-jar connector/mod/build/libs/aibrain-connector-0.1.0.jar
"""
from __future__ import annotations

import argparse
import json
import shutil
import urllib.request
from pathlib import Path

UA = {"User-Agent": "AIBrain-ConnectorSetup/0.1"}
META = "https://meta.fabricmc.net/v2/versions/loader/{mc}/{loader}/profile/json"
FABRIC_API = ("https://maven.fabricmc.net/net/fabricmc/fabric-api/fabric-api/"
              "{ver}/fabric-api-{ver}.jar")


def fetch(url: str) -> bytes:
    request = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(request, timeout=120) as response:
        return response.read()


def download(url: str, target: Path) -> None:
    if target.is_file() and target.stat().st_size > 0:
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_suffix(target.suffix + ".part")
    tmp.write_bytes(fetch(url))
    tmp.replace(target)


def maven_path(name: str) -> str:
    group, artifact, version, *rest = name.split(":")
    classifier = f"-{rest[0]}" if rest else ""
    return f"{group.replace('.', '/')}/{artifact}/{version}/{artifact}-{version}{classifier}.jar"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", default="connector")
    parser.add_argument("--mc", default="26.3")
    parser.add_argument("--loader", default="0.20.1")
    parser.add_argument("--fabric-api", default="0.169.0+26.3")
    parser.add_argument("--mod-jar", default="connector/mod/build/libs/aibrain-connector-0.1.0.jar")
    args = parser.parse_args()

    client = Path(args.root).resolve() / "client"
    version_id = f"fabric-loader-{args.loader}-{args.mc}"
    version_dir = client / "versions" / version_id
    profile_path = version_dir / f"{version_id}.json"
    if profile_path.is_file():  # offline re-run (e.g. container start): no network needed
        profile = json.loads(profile_path.read_text())
    else:
        profile = json.loads(fetch(META.format(mc=args.mc, loader=args.loader)))
        version_dir.mkdir(parents=True, exist_ok=True)
        profile_path.write_text(json.dumps(profile, indent=2))
    print(f"profile {version_id}: {len(profile['libraries'])} libraries")

    for library in profile["libraries"]:
        relative = maven_path(library["name"])
        base = library.get("url", "https://maven.fabricmc.net/").rstrip("/") + "/"
        download(base + relative, client / "libraries" / relative)

    mods = client / "mods"
    mods.mkdir(parents=True, exist_ok=True)
    download(FABRIC_API.format(ver=args.fabric_api), mods / f"fabric-api-{args.fabric_api}.jar")

    mod_jar = Path(args.mod_jar)
    if mod_jar.is_file():
        shutil.copy2(mod_jar, mods / mod_jar.name)
        print(f"mod {mod_jar.name} -> {mods}")
    else:
        print(f"WARNING: {mod_jar} missing - build connector/mod first")
    print("ok:", sorted(p.name for p in mods.iterdir()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
