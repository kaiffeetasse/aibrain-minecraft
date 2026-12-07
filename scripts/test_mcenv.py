import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))

import mcenv  # noqa: E402


class McEnvTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.addCleanup(self.tmp.cleanup)
        patcher = mock.patch.object(mcenv, "ROOT", self.root)
        patcher.start()
        self.addCleanup(patcher.stop)
        env_patcher = mock.patch.dict(os.environ, {}, clear=False)
        env_patcher.start()
        self.addCleanup(env_patcher.stop)
        for key in [k for k in os.environ if k.startswith("AIBRAIN_")]:
            del os.environ[key]

    def test_env_overrides_dotenv(self):
        (self.root / ".env").write_text('AIBRAIN_RCON_PASSWORD="fromfile"\nAIBRAIN_RCON_PORT=1111\n')
        os.environ["AIBRAIN_RCON_PASSWORD"] = "fromenv"
        host, port, password = mcenv.rcon_settings()
        self.assertEqual((host, port, password), ("127.0.0.1", 1111, "fromenv"))

    def test_missing_password_exits(self):
        with self.assertRaises(SystemExit) as ctx:
            mcenv.rcon_settings()
        self.assertEqual(str(ctx.exception), "AIBRAIN_RCON_PASSWORD missing (.env)")

    def test_server_dir_prefers_env(self):
        (self.root / "testserver-survival").mkdir()
        custom = self.root / "custom"
        os.environ["AIBRAIN_SERVER_DIR"] = str(custom)
        self.assertEqual(mcenv.server_dir(), custom)
        self.assertEqual(mcenv.log_path(), custom / "logs" / "latest.log")
        self.assertFalse(mcenv.is_docker())

    def test_docker_fallback(self):
        self.assertEqual(mcenv.server_dir(), self.root / "docker" / "mc-data")
        self.assertTrue(mcenv.is_docker())
        (self.root / "testserver-survival").mkdir()
        self.assertEqual(mcenv.server_dir(), self.root / "testserver-survival")
        self.assertFalse(mcenv.is_docker())

    def test_start_server_docker_nonzero_exit(self):
        with mock.patch.object(mcenv.subprocess, "run", return_value=mock.Mock(returncode=1)):
            with self.assertRaisesRegex(RuntimeError, r"docker compose up -d mc failed \(exit 1\)"):
                mcenv.start_server()

    def test_start_server_docker_missing_binary(self):
        with mock.patch.object(mcenv.subprocess, "run", side_effect=FileNotFoundError("docker")):
            with self.assertRaisesRegex(RuntimeError, "docker not found"):
                mcenv.start_server()


if __name__ == "__main__":
    unittest.main()
