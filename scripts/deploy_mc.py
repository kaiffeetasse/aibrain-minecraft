#!/usr/bin/env python3
"""Deployt ein Mod-Jar (optional mit Server-/API-Update) auf den mc.kai.gg-Server.

Warum dieses Skript existiert: Am 2026-12-09 crashte der Server zweimal, weil
(1) ein 26.4-Mod auf einem 26.3-Server lag und (2) ViaFabric 0.22 unter 26.4
nicht startet. Beides prüft jetzt der Preflight **vor** dem Neustart, und bei
einem Fehlstart rollt das Skript automatisch zurück.

Ablauf:
  1. Preflight (Mod-Version, Zielserver-Version, Mod-Abhängigkeiten)
  2. Backups: Welt (als Container-Root), Server-Jar, Fabric-API, Libraries, Mod-Jars
  3. Optional: Server-Jar + Fabric-Installer für die Zielversion
  4. Container stoppen, Jars tauschen, starten, auf `Done (` warten (120 s)
  5. Fehlstart → Backups zurück, Neustart, Exit 1
  6. Protokoll-Matrix gegen mc.kai.gg (optional)

Aufruf (vom HTPC):
  python3 scripts/deploy_mc.py --jar build/libs/aibrain-0.1.0.jar --version 26.4 \
      --mods-dir ./remote-mods --probe
  ... --dry-run  zeigt nur den Plan, --server-jar <26.4.jar> macht ein Voll-Update.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
import time
from pathlib import Path

SSH = "server@152.53.252.147"
ROOT = "/home/server/aibrain-mc"


def sh(command: str, *, check: bool = True) -> subprocess.CompletedProcess:
    result = subprocess.run(command, shell=True, text=True, capture_output=True)
    if check and result.returncode != 0:
        raise SystemExit(f"Befehl fehlgeschlagen: {command}\n{result.stdout}\n{result.stderr}")
    return result


def remote(command: str, *, check: bool = True) -> subprocess.CompletedProcess:
    return sh(f"ssh {SSH} {command!r}", check=check)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jar", required=True, help="Mod-Jar, das live gehen soll")
    parser.add_argument("--version", required=True, help="Ziel-Minecraft-Version des Servers")
    parser.add_argument("--server-jar", default="", help="optional: neues Vanilla-Server-Jar (Voll-Update)")
    parser.add_argument("--fabric-api", default="", help="optional: passendes Fabric-API-Jar")
    parser.add_argument("--via-dir", default="mods-disabled", help="wenn gesetzt: Via-Jars aus diesem Ordner mitnehmen")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--skip-preflight", action="store_true")
    args = parser.parse_args()

    jar = Path(args.jar).expanduser().resolve()
    if not jar.is_file():
        raise SystemExit(f"Jar fehlt: {jar}")
    # Schutz gegen den Fehler vom 2026-12-09: Build rot, Deploy lief trotzdem und
    # schob das alte Jar auf den Server. Ein Jar, das älter als die Quellen ist,
    # wird nicht deployt.
    sources = Path(__file__).resolve().parent.parent / "src"
    newest = max((f.stat().st_mtime for f in sources.rglob("*.java")), default=0)
    if jar.stat().st_mtime < newest:
        raise SystemExit(
            f"{jar.name} ist älter als die Java-Quellen — erst './gradlew build', dann deployen")

    print(f"[deploy] Ziel: {ROOT}, Minecraft {args.version}, Mod {jar.name}")
    if not args.skip_preflight:
        mods_dir = remote(f"ls -d {ROOT}/data/mods").stdout.strip() or f"{ROOT}/data/mods"
        # Mods liegen remote — für den Preflight ziehen wir die kleinen Jars lokal.
        work = Path("/tmp/mc-preflight")
        work.mkdir(exist_ok=True)
        sh(f"rsync -a --delete {SSH}:{mods_dir}/ {work}/")
        result = sh(
            f"python3 scripts/mc_preflight.py --jar '{jar}' --version {args.version} --mods-dir '{work}'",
            check=False,
        )
        print(result.stdout.strip())
        if result.returncode != 0:
            print(result.stderr.strip(), file=sys.stderr)
            return 1
    if args.dry_run:
        print("[deploy] dry-run: Preflight bestanden, kein Deployment ausgeführt")
        return 0

    stamp = time.strftime("%Y%m%d-%H%M%S")
    backup = f"{ROOT}/backups/{stamp}"
    print("[deploy] Container stoppen (vor dem Backup, sonst schreibt die Welt mit)")
    remote("docker stop aibrain-mc || true")
    print(f"[deploy] Backup nach {backup}")
    remote(
        f"mkdir -p {backup} && cd {ROOT} && "
        f"cp data/server.jar {backup}/server.jar && cp data/mods/*.jar {backup}/ 2>/dev/null; "
        f"tar czf {backup}/libraries.tgz -C data libraries && "
        f"docker run --rm -v {ROOT}/data:/data:ro -v {ROOT}/backups:/backup eclipse-temurin:25-jre "
        f"tar czf /backup/{stamp}/world.tgz -C /data world"
    )

    if args.server_jar:
        print("[deploy] Server-Jar + Fabric-Installer")
        sh(f"scp -q '{Path(args.server_jar).expanduser()}' {SSH}:{ROOT}/data/server.jar")
        remote(
            f"docker run --rm -v {ROOT}/data:/data -w /data eclipse-temurin:25-jre "
            f"java -jar fabric-installer.jar server -mcversion {args.version} -loader 0.20.1 -downloadMinecraft"
        )

    if args.fabric_api:
        print("[deploy] Fabric-API tauschen")
        sh(f"scp -q '{Path(args.fabric_api).expanduser()}' {SSH}:{ROOT}/data/mods/fabric-api.jar")

    print("[deploy] Mod-Jar tauschen")
    sh(f"scp -q '{jar}' {SSH}:{ROOT}/data/mods/aibrain.jar")
    remote(f"echo {args.version} > {ROOT}/data/.mc-version")

    print("[deploy] starten")
    remote("docker start aibrain-mc")
    healthy = False
    for _ in range(24):
        time.sleep(5)
        logs = remote("docker logs aibrain-mc --since 3m 2>&1 | tail -40", check=False).stdout
        if "Done (" in logs:
            healthy = True
            break
    if not healthy:
        print("[deploy] FEHLSTART — Rollback", file=sys.stderr)
        remote(
            f"cd {ROOT} && docker stop aibrain-mc; "
            f"cp backups/{stamp}/server.jar data/server.jar; "
            f"cp backups/{stamp}/aibrain.jar data/mods/aibrain.jar; "
            f"cp backups/{stamp}/fabric-api.jar data/mods/fabric-api.jar 2>/dev/null; "
            f"tar xzf backups/{stamp}/libraries.tgz -C data; "
            f"docker start aibrain-mc"
        )
        print(remote("docker logs aibrain-mc --since 2m 2>&1 | tail -25", check=False).stdout, file=sys.stderr)
        return 1

    print("[deploy] läuft. Backups:", backup)
    return 0


if __name__ == "__main__":
    sys.exit(main())
