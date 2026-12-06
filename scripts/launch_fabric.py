#!/usr/bin/env python3
"""Launch the Fabric client headless (Xvfb) with the connector mod.

Reads the Fabric version JSON installed by the Fabric installer, merges the
inherited vanilla libraries, builds the classpath and starts KnotClient.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
from pathlib import Path


def find_java() -> str:
    """JAVA_HOME (docker image, scripts/mac/env.sh) > legacy ~/.local/jdk-25 > PATH."""
    candidates = []
    if os.environ.get("JAVA_HOME"):
        candidates.append(Path(os.environ["JAVA_HOME"]) / "bin" / "java")
    candidates.append(Path.home() / ".local" / "jdk-25" / "bin" / "java")
    for candidate in candidates:
        if candidate.is_file():
            return str(candidate)
    return shutil.which("java") or "java"


def allowed(rules: list[dict] | None) -> bool:
    if not rules:
        return True
    result = False
    for rule in rules:
        action = rule.get("action") == "allow"
        os_name = rule.get("os", {}).get("name")
        if os_name is None or os_name == "linux":
            result = action
    return result


def maven_path(name: str) -> str:
    """group:artifact:version[:classifier] -> relative path in a libraries dir."""
    parts = name.split(":")
    group, artifact, version = parts[0], parts[1], parts[2]
    classifier = f"-{parts[3]}" if len(parts) > 3 else ""
    return f"{group.replace('.', '/')}/{artifact}/{version}/{artifact}-{version}{classifier}.jar"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", default="connector")
    parser.add_argument("--server", default="")
    parser.add_argument("--username", default="HeadlessBot")
    parser.add_argument("--port", type=int, default=8799)
    parser.add_argument("--memory", default="2G")
    parser.add_argument("--bind", default="127.0.0.1", help="API bind address (0.0.0.0 inside docker)")
    args = parser.parse_args()

    root = Path(args.root).resolve()
    fabric_dir = root / "client" / "versions" / "fabric-loader-0.20.1-26.3"
    if not (fabric_dir / "fabric-loader-0.20.1-26.3.json").is_file():
        raise SystemExit(f"no Fabric client in {fabric_dir} - run scripts/connector_setup.py first")
    fabric_json = json.loads((fabric_dir / "fabric-loader-0.20.1-26.3.json").read_text())
    vanilla_json = json.loads((root / "versions" / "26.3" / "26.3.json").read_text())

    jars: list[str] = []
    for library in vanilla_json["libraries"] + fabric_json["libraries"]:
        if not allowed(library.get("rules")):
            continue
        artifact = library.get("downloads", {}).get("artifact")
        if artifact:
            candidates = [root / "libraries" / artifact["path"], root / "client" / "libraries" / artifact["path"]]
        else:
            # Fabric libraries carry only maven coordinates, no download block.
            relative = maven_path(library.get("name", ""))
            candidates = [root / "client" / "libraries" / relative, root / "libraries" / relative]
        for path in candidates:
            if path.is_file():
                jars.append(str(path))
                break
    jars.append(str(root / "versions" / "26.3" / "26.3.jar"))

    main_class = fabric_json.get("mainClass", "net.fabricmc.loader.impl.launch.knot.KnotClient")
    mods = root / "client" / "mods"
    mods.mkdir(parents=True, exist_ok=True)

    command = [
        find_java(),
        f"-Xmx{args.memory}",
        f"-Djava.library.path={root / 'natives'}",
        f"-Dconnector.port={args.port}",
        f"-Dconnector.bind={args.bind}",
    ]
    if args.server:
        command.append(f"-Dconnector.server={args.server}")
    command += [
        f"-Dfabric.gameJarPath={root / 'versions' / '26.3' / '26.3.jar'}",
        "-cp", ":".join(jars),
        main_class,
        "--username", args.username,
        "--version", "26.3",
        "--gameDir", str(root / "client"),
        "--assetsDir", str(root / "assets"),
        "--assetIndex", vanilla_json["assetIndex"]["id"],
        "--accessToken", "0",
    ]
    env = dict(os.environ)
    env.setdefault("DISPLAY", ":99")
    print("launching:", " ".join(command[:6]), "…")
    return subprocess.call(command, env=env)


if __name__ == "__main__":
    raise SystemExit(main())
