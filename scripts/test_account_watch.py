#!/usr/bin/env python3
"""Tests für scripts/account_watch.sh (F-048).

Der Skriptpfad läuft als root aus einer systemd-.path-Unit; hier wird er mit
Stubs für `systemctl` und `python3` in einem temporären Verzeichnis ausgeführt,
damit beide Zweige belegt sind: Token gültig → `start`, Token ungültig → kein Start.
"""

from __future__ import annotations

import os
import stat
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "account_watch.sh"


class AccountWatchTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.bin = self.dir / "bin"
        self.bin.mkdir()
        self.repo = self.dir / "repo"
        self.repo.mkdir()
        self.account = self.dir / "account.json"
        self.account.write_text('{"access_token": "x"}')
        self.calls = self.dir / "systemctl.log"

    def _stub(self, name: str, body: str) -> None:
        path = self.bin / name
        path.write_text(body)
        path.chmod(path.stat().st_mode | stat.S_IEXEC)

    def _run(self, token_ok: bool, state: str = "failed", state_rc: int = 3):
        self.state = state
        self.state_rc = state_rc
        self._stub("systemctl", f"""#!/usr/bin/env bash
printf '%s\\n' "$*" >> "{self.calls}"
if [ "$1" = "is-active" ]; then echo "{state}"; exit {state_rc}; fi
exit 0
""")
        self._stub("python3", f"""#!/usr/bin/env bash
echo "OK: SuperAnii (uuid) — Token gültig"
exit {0 if token_ok else 1}
""")
        env = dict(os.environ)
        env.update(
            ACCOUNT_FILE=str(self.account),
            REPO_DIR=str(self.repo),
            PATH=f"{self.bin}:{env.get('PATH', '')}",
        )
        return subprocess.run(
            ["/usr/bin/env", "bash", str(SCRIPT)],
            capture_output=True,
            text=True,
            env=env,
            timeout=30,
        )

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def _log(self) -> str:
        return self.calls.read_text() if self.calls.exists() else ""

    def test_valid_token_starts_service(self) -> None:
        result = self._run(token_ok=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        log = self._log()
        self.assertIn("reset-failed aibrain-client.service", log)
        self.assertIn("start aibrain-client.service", log)
        self.assertNotIn("restart", log)
        self.assertIn("Token gültig", result.stdout)

    def test_invalid_token_does_not_start(self) -> None:
        result = self._run(token_ok=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn("start aibrain-client.service", self._log())
        self.assertIn("Token weiterhin ungültig", result.stdout)

    def test_running_service_is_left_alone(self) -> None:
        result = self._run(token_ok=True, state="active", state_rc=0)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn("start", self._log())
        self.assertIn("kein Eingriff", result.stdout)


if __name__ == "__main__":
    unittest.main()
