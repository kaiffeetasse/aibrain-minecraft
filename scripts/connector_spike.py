#!/usr/bin/env python3
"""Connector spike: fetch a real Minecraft client and run it headless.

Goal of the spike: prove that a client-side bot can join an arbitrary server
(no mod, no RCON) by launching the genuine 26.3 client inside Xvfb. If this
works, the "enter an IP, a player joins" feature is buildable on top of it.

Steps:
  1. resolve the version JSON for the requested version
  2. download client.jar, every library (linux rules) and the asset index+objects
  3. extract natives
  4. print the exact java command line to launch it

Usage: python3 scripts/connector_spike.py --version 26.3 --out connector
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import sys
import time
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

MANIFEST = "https://launchermeta.mojang.com/mc/game/version_manifest_v2.json"
UA = {"User-Agent": "AIBrain-ConnectorSpike/0.1"}


def fetch_json(url: str) -> dict:
    request = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(request, timeout=60) as response:
        return json.load(response)


def download(url: str, target: Path, attempts: int = 4) -> None:
    """Fetch url to target (skips existing files); retries stalled/failed reads."""
    if target.is_file() and target.stat().st_size > 0:
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_suffix(target.suffix + ".part")
    for attempt in range(1, attempts + 1):
        try:
            request = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(request, timeout=60) as response, tmp.open("wb") as handle:
                while chunk := response.read(1 << 20):
                    handle.write(chunk)
            tmp.replace(target)
            return
        except (OSError, TimeoutError) as error:  # URLError is an OSError
            if isinstance(error, urllib.error.HTTPError) and error.code < 500:
                raise  # 4xx will not get better by retrying
            if attempt == attempts:
                raise
            print(f"  retry {attempt}/{attempts - 1} {target.name}: {error}", flush=True)
            time.sleep(2 * attempt)


def allowed(rules: list[dict] | None) -> bool:
    """Minecraft library rules: last matching rule wins; default allow."""
    if not rules:
        return True
    result = False
    for rule in rules:
        action = rule.get("action") == "allow"
        os_name = rule.get("os", {}).get("name")
        if os_name is None or os_name == "linux":
            result = action
    return result


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--version", default="26.3")
    parser.add_argument("--out", default="connector")
    args = parser.parse_args()

    out = Path(args.out).resolve()
    versions = out / "versions" / args.version
    libs = out / "libraries"
    natives = out / "natives"
    assets = out / "assets"

    manifest = fetch_json(MANIFEST)
    entry = next((v for v in manifest["versions"] if v["id"] == args.version), None)
    if entry is None:
        print(f"version {args.version} not in the manifest", file=sys.stderr)
        return 2
    print(f"version {args.version} ({entry['type']}, {entry['releaseTime'][:10]})")

    version_json = fetch_json(entry["url"])
    versions.mkdir(parents=True, exist_ok=True)
    (versions / f"{args.version}.json").write_text(json.dumps(version_json, indent=2))

    client = version_json["downloads"]["client"]
    client_jar = versions / f"{args.version}.jar"
    print(f"client jar {client['size'] / 1e6:.1f} MB")
    download(client["url"], client_jar)

    classpath: list[Path] = []
    for library in version_json["libraries"]:
        if not allowed(library.get("rules")):
            continue
        downloads = library.get("downloads", {})
        artifact = downloads.get("artifact")
        if artifact:
            target = libs / artifact["path"]
            download(artifact["url"], target)
            classpath.append(target)
        for classifier, native in (downloads.get("classifiers") or {}).items():
            if "linux" not in classifier and "natives-linux" not in classifier:
                continue
            target = libs / native["path"]
            download(native["url"], target)
            natives.mkdir(parents=True, exist_ok=True)
            with zipfile.ZipFile(target) as archive:
                archive.extractall(natives)

    asset_index = version_json["assetIndex"]
    index_path = assets / "indexes" / f"{asset_index['id']}.json"
    print(f"asset index {asset_index['id']}")
    download(asset_index["url"], index_path)
    index = json.loads(index_path.read_text())
    total = len(index["objects"])
    print(f"assets: {total} objects")
    from concurrent.futures import ThreadPoolExecutor  # noqa: PLC0415

    def fetch_asset(digest: str) -> None:
        target = assets / "objects" / digest[:2] / digest
        download(f"https://resources.download.minecraft.net/{digest[:2]}/{digest}", target)

    digests = sorted({obj["hash"] for obj in index["objects"].values()})
    with ThreadPoolExecutor(max_workers=16) as pool:
        for done, _ in enumerate(pool.map(fetch_asset, digests), 1):
            if done % 500 == 0:
                print(f"  {done}/{len(digests)} assets", flush=True)

    cp = ":".join(str(path) for path in classpath + [client_jar])
    launch = (
        f"DISPLAY=:99 {os.path.expanduser('~/.local/jdk-25/bin/java')} "
        f"-Djava.library.path={natives} -Xmx2G "
        f"-cp {cp} net.minecraft.client.main.Main "
        f"--username {args.username if hasattr(args, 'username') else 'AIBrainBot'} "
        f"--version {args.version} --gameDir {out / 'run'} "
        f"--assetsDir {assets} --assetIndex {asset_index['id']} "
        f"--accessToken 0 --userType legacy --versionType release"
    )
    (out / "launch.sh").write_text("#!/bin/bash\nset -e\n" + launch + "\n")
    (out / "launch.sh").chmod(0o755)
    print("\nlaunch command written to", out / "launch.sh")
    print(launch[:400])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
