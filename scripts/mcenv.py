"""Shared environment helpers for the lab/survival harness (docker or local server)."""
from __future__ import annotations

import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load_env(root: Path | None = None) -> dict[str, str]:
    """Values from ``<root>/.env`` overlaid with AIBRAIN_* from os.environ (env wins)."""
    root = ROOT if root is None else root
    env: dict[str, str] = {}
    path = root / ".env"
    if path.exists():
        for line in path.read_text().splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, value = line.split("=", 1)
                env[key.strip()] = value.strip().strip('"').strip("'")
    env.update({k: v for k, v in os.environ.items() if k.startswith("AIBRAIN_")})
    return env


def rcon_settings() -> tuple[str, int, str]:
    env = load_env()
    password = env.get("AIBRAIN_RCON_PASSWORD")
    if not password:
        raise SystemExit("AIBRAIN_RCON_PASSWORD missing (.env)")
    return "127.0.0.1", int(env.get("AIBRAIN_RCON_PORT", "25576")), password


def server_dir() -> Path:
    explicit = load_env().get("AIBRAIN_SERVER_DIR")
    if explicit:
        return Path(explicit)
    local = ROOT / "testserver-survival"
    return local if local.exists() else ROOT / "docker" / "mc-data"


def is_docker() -> bool:
    return server_dir().parts[-2:] == ("docker", "mc-data")


def log_path() -> Path:
    return server_dir() / "logs" / "latest.log"


def start_server() -> None:
    """Start the server; raises RuntimeError if the docker start fails."""
    if is_docker():
        try:
            result = subprocess.run(["docker", "compose", "up", "-d", "mc"], cwd=ROOT, check=False)
        except FileNotFoundError as error:
            raise RuntimeError(f"docker not found, cannot start mc: {error}") from error
        if result.returncode != 0:
            raise RuntimeError(f"docker compose up -d mc failed (exit {result.returncode})")
        return
    env = dict(os.environ)
    env_file = Path.home() / ".hermes" / ".env"
    if env_file.is_file():
        for line in env_file.read_text().splitlines():
            if "=" in line and not line.strip().startswith("#"):
                key, value = line.split("=", 1)
                env.setdefault(key.strip(), value.strip().strip('"').strip("'"))
    subprocess.Popen(
        ["bash", "-lc", "exec ~/.local/jdk-25/bin/java -Xms1G -Xmx2G -jar fabric-server-launch.jar nogui"],
        cwd=server_dir(), env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
