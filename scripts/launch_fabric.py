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
import socket
import subprocess
import time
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


def port_in_use(port: int, host: str) -> bool:
    """Kann ein Client diesen API-Port noch binden?

    Known Issue 31: der Dienst-Client hält 18799. Ein zweiter Launch auf demselben
    Port starb bisher tief im Spiel-Start mit einer nichtssagenden Java-Meldung;
    jetzt bricht der Start sofort mit einem lesbaren Satz ab.
    """
    probe = "0.0.0.0" if host in ("", "127.0.0.1") else host
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            sock.bind((probe, port))
        except OSError:
            return True
    return False


def find_free_display(limit: int = 40) -> tuple[str, subprocess.Popen] | None:
    """Startet ein eigenes Xvfb auf dem ersten freien Display und gibt es zurück.

    Ein bereits laufendes Xvfb hilft nicht, wenn es mit `-auth` gestartet wurde:
    der Client läuft unter einem anderen Konto/Env und bekommt dann
    "Can't connect to X11 window server".
    """
    for number in range(99, 99 + limit):
        if Path(f"/tmp/.X{number}-lock").exists() or Path(f"/tmp/.X11-unix/X{number}").exists():
            continue
        display = f":{number}"
        try:
            process = subprocess.Popen(
                ["Xvfb", display, "-screen", "0", "1280x720x24", "-nolisten", "tcp"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        except FileNotFoundError:
            return None
        for _ in range(40):
            if Path(f"/tmp/.X11-unix/X{number}").exists():
                time.sleep(0.5)
                return display, process
            if process.poll() is not None:
                break
            time.sleep(0.1)
    return None


class AccountBlocked(RuntimeError):
    """access_token nachweislich abgelaufen und nicht erneuerbar (F-048)."""


def resolve_account(path, ensure=None, profile_fn=None):
    """F-048: Token vor dem Start prüfen und bei totem Token ehrlich abbrechen.

    ``ensure_account`` erneuert per refresh_token. Klappt das nicht, wird der
    vorhandene Token gegen ``/minecraft/profile`` geprüft: gültig → Start wie
    bisher, nachweislich abgelehnt → ``AccountBlocked`` (Exit 3). Sonst startet
    der Client mit einem toten Token und verbindet sich endlos neu — im
    Serverlog nur ``Disconnected``, ohne Fehlermeldung (F-017).
    """
    from mc_token import TokenError, ensure_account, load, profile

    path = Path(path).expanduser()
    account = load(path)
    ensure = ensure or ensure_account
    profile_fn = profile_fn or profile
    try:
        return ensure(path)
    except TokenError as error:
        try:
            who = profile_fn(account.get("access_token") or "")
        except TokenError as net_error:
            print(f"WARNUNG: Token-Prüfung ohne Netz nicht möglich ({net_error}) — Start mit vorhandenem Token.")
            return account
        if who is not None:
            print(f"WARNUNG: Token-Erneuerung fehlgeschlagen ({error}) — vorhandener Token ist noch gültig.")
            return account
        raise AccountBlocked(
            f"access_token in {path} ist abgelaufen und nicht erneuerbar ({error}). "
            "Der Client startet deshalb nicht (sonst 20-s-Reconnect-Schleife, Serverlog nur "
            "'Disconnected'). Neu einloggen: ~/.local/venvs/mclogin/bin/python scripts/ms_login.py "
            "(Device-Code, Mensch nötig), danach: sudo systemctl restart aibrain-client"
        ) from error


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", default="connector")
    parser.add_argument("--server", default="")
    parser.add_argument("--mc", default="26.4", help="Minecraft-Version des Client-Profils (Mods sind für 26.4 gebaut)")
    parser.add_argument("--username", default="HeadlessBot")
    parser.add_argument("--port", type=int, default=18799, help="API-Port des Connectors (18799; 8799 ist auf dieser Maschine belegt)")
    parser.add_argument("--memory", default="2G")
    parser.add_argument("--bind", default="127.0.0.1", help="API bind address (0.0.0.0 inside docker)")
    parser.add_argument(
        "--game-dir",
        default="",
        help="per-client instance dir (default <root>/client); mods/assets/libraries stay shared",
    )
    parser.add_argument(
        "--display",
        default="",
        help="X display for LWJGL; ohne Angabe startet das Skript ein eigenes Xvfb "
        "(ein fremdes :99 mit -auth ist für diesen Prozess nicht nutzbar)",
    )
    parser.add_argument(
        "--account-file",
        default="",
        help="JSON mit {name, uuid, access_token} (z. B. ~/.secrets/mc-account.json); ohne: offline, accessToken 0",
    )
    parser.add_argument(
        "--check-account",
        action="store_true",
        help="nur den Token prüfen (Exit 3 = abgelaufen/nicht erneuerbar), kein Java-Start",
    )
    args = parser.parse_args()

    if args.check_account:
        if not args.account_file:
            print("FEHLER: --check-account braucht --account-file")
            return 2
        try:
            account = resolve_account(args.account_file)
        except AccountBlocked as blocked:
            print(f"FEHLER: {blocked}")
            return 3
        print(f"OK: {account.get('name')} — access_token gültig")
        return 0

    if port_in_use(args.port, args.bind):
        raise SystemExit(
            f"Port {args.port} ist belegt (Dienst-Client oder ein anderer Client läuft) "
            f"— einen freien Port mit --port wählen"
        )

    root = Path(args.root).resolve()
    mc = args.mc
    fabric_dir = root / "client" / "versions" / f"fabric-loader-0.20.1-{mc}"
    if not (fabric_dir / f"fabric-loader-0.20.1-{mc}.json").is_file():
        raise SystemExit(f"no Fabric client in {fabric_dir} - run scripts/connector_setup.py --mc {mc} first")
    fabric_json = json.loads((fabric_dir / f"fabric-loader-0.20.1-{mc}.json").read_text())
    vanilla_json = json.loads((root / "versions" / mc / f"{mc}.json").read_text())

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
    jars.append(str(root / "versions" / mc / f"{mc}.jar"))

    main_class = fabric_json.get("mainClass", "net.fabricmc.loader.impl.launch.knot.KnotClient")
    mods = root / "client" / "mods"
    mods.mkdir(parents=True, exist_ok=True)

    # CON-7/WEB-1: several clients must not share options.txt, logs, saves or
    # the lock files of one gameDir. A client dir is a thin instance: mods are
    # shared through a symlink, options.txt is copied once. Libraries, assets
    # and the version JSON stay in the shared root.
    game_dir = Path(args.game_dir).resolve() if args.game_dir else (root / "client")
    game_dir.mkdir(parents=True, exist_ok=True)
    if game_dir != (root / "client").resolve():
        client_mods = game_dir / "mods"
        if not client_mods.exists():
            client_mods.symlink_to(mods, target_is_directory=True)
        options = game_dir / "options.txt"
        if not options.exists() and (root / "client" / "options.txt").is_file():
            shutil.copyfile(root / "client" / "options.txt", options)

    command = [
        find_java(),
        f"-Xmx{args.memory}",
        f"-Djava.library.path={root / 'natives'}",
        f"-Dconnector.port={args.port}",
        f"-Dconnector.bind={args.bind}",
        # F-041: eigene Platzierungen ueberleben den Neustart, sonst tunnelt der
        # A*-Dig-Pfad wieder durch die selbst geflickten Wandzellen (F-023).
        f"-Daibrain.ownBlocks={game_dir / 'own-blocks.txt'}",
    ]
    if args.server:
        command.append(f"-Dconnector.server={args.server}")
    # Online-mode login: a real Microsoft session turns the headless client into
    # a normal player (CON-1). Without an account file we stay offline with token 0.
    username = args.username
    access_token = "0"
    account_uuid = ""
    if args.account_file:
        # F-048: MS-Tokens gelten ~24 h. Vor dem Start prüfen und bei 401 aus dem
        # refresh_token erneuern — sonst verbindet der Client endlos mit einem
        # abgelaufenen Token ("Disconnected" im Serverlog, keine Fehlermeldung).
        try:
            account = resolve_account(args.account_file)
        except AccountBlocked as blocked:
            print(f"FEHLER: {blocked}")
            return 3
        if not account.get("access_token"):
            raise SystemExit(f"{args.account_file}: kein access_token")
        username = account.get("name") or username
        access_token = account["access_token"]
        account_uuid = account.get("uuid") or ""

    command += [
        f"-Dfabric.gameJarPath={root / 'versions' / mc / f'{mc}.jar'}",
        "-cp", ":".join(jars),
        main_class,
        "--username", username,
        "--version", mc,
        "--gameDir", str(game_dir),
        "--assetsDir", str(root / "assets"),
        "--assetIndex", vanilla_json["assetIndex"]["id"],
        "--accessToken", access_token,
    ]
    if account_uuid:
        command += ["--uuid", account_uuid]
    xvfb = None
    if args.display:
        display = args.display
    else:
        started = find_free_display()
        if started is None:
            raise SystemExit("kein freier X-Display für den Client (Xvfb fehlt oder alle Displays belegt)")
        display, xvfb = started
    env = dict(os.environ)
    env["DISPLAY"] = display
    print("launching:", " ".join(command[:6]), "…")
    try:
        return subprocess.call(command, env=env)
    finally:
        if xvfb is not None and xvfb.poll() is None:
            xvfb.terminate()


if __name__ == "__main__":
    raise SystemExit(main())
