"""Unit tests for the per-server flock (OPS-6 step 2).

No Minecraft, no RCON, no LLM: every test uses a temporary directory as the
"server dir" and proves the three properties the lock was introduced for:

* a second process (or a second open in this process) is rejected at once,
* the holder's purpose/pid is visible for the error message,
* the kernel releases the lock when the process dies — even on ``kill -9``,
  so no file has to be deleted by hand.
"""
import os
import signal
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from serverlock import (  # noqa: E402
    LOCK_NAME,
    ServerBusy,
    _lock_path,
    holder,
    server_lock,
)

SCRIPTS = Path(__file__).resolve().parent

HOLDER = textwrap.dedent("""
    import sys, time
    sys.path.insert(0, {scripts!r})
    from pathlib import Path
    from serverlock import server_lock
    with server_lock({purpose!r}, server_dir=Path({server!r})):
        print("ready", flush=True)
        time.sleep({seconds})
    """)


class Holder:
    """Child process that takes the lock and stays alive until stopped."""

    def __init__(self, server: Path, purpose: str, seconds: int = 60):
        self.proc = subprocess.Popen(
            [sys.executable, "-c", HOLDER.format(
                scripts=str(SCRIPTS), server=str(server), purpose=purpose, seconds=seconds)],
            stdout=subprocess.PIPE,
            text=True,
        )
        assert self.proc.stdout is not None
        ready = self.proc.stdout.readline().strip()
        if ready != "ready":
            self.proc.kill()
            raise AssertionError(f"child did not take the lock: {ready!r}")

    @property
    def pid(self) -> int:
        return self.proc.pid

    def kill(self, sig: int = signal.SIGKILL) -> None:
        if self.proc.poll() is None:
            os.kill(self.proc.pid, sig)
        self.proc.wait(timeout=10)
        if self.proc.stdout is not None and not self.proc.stdout.closed:
            self.proc.stdout.close()


class LockTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.server = Path(self.tmp.name) / "server"
        self.server.mkdir()

    def test_free_server_has_no_holder(self):
        self.assertIsNone(holder(self.server))

    def test_lock_file_lives_in_server_dir(self):
        with server_lock("probe", self.server) as info:
            self.assertEqual(Path(info["lock_path"]), self.server / LOCK_NAME)
            self.assertTrue((self.server / LOCK_NAME).exists())

    def test_second_lock_in_same_process_is_busy_and_names_the_holder(self):
        with server_lock("lab:wood-to-sword", self.server) as info:
            with self.assertRaises(ServerBusy) as caught:
                with server_lock("survival", self.server):
                    self.fail("second lock must not be granted")
            self.assertEqual(caught.exception.holder.get("purpose"), "lab:wood-to-sword")
            self.assertEqual(caught.exception.holder.get("pid"), os.getpid())
            self.assertIn("server busy: lab:wood-to-sword", caught.exception.message)
            self.assertEqual(info["purpose"], "lab:wood-to-sword")
        self.assertIsNone(holder(self.server))

    def test_lock_is_free_again_after_the_block(self):
        with server_lock("first", self.server):
            pass
        with server_lock("second", self.server) as info:
            self.assertEqual(info["purpose"], "second")

    def spawn_holder(self, purpose: str = "survival", seconds: int = 60) -> Holder:
        child = Holder(self.server, purpose, seconds)
        self.addCleanup(child.kill)
        return child

    def test_holder_reports_a_live_child_process(self):
        child = self.spawn_holder("survival")
        info = holder(self.server)
        self.assertIsNotNone(info)
        self.assertEqual(info["purpose"], "survival")
        self.assertEqual(info["pid"], child.pid)
        with self.assertRaises(ServerBusy):
            with server_lock("lab:wood-to-sword", self.server):
                self.fail("child holds the lock")
        child.kill()
        self.assertIsNone(holder(self.server))

    def test_kill_9_releases_the_lock_without_deleting_anything(self):
        """AC4: after ``kill -9`` the next run starts without manual cleanup."""
        child = self.spawn_holder("survival", seconds=120)
        child.kill()

        # The file is still there — nobody deleted it, nobody had to.
        lock_file = self.server / LOCK_NAME
        self.assertTrue(lock_file.exists())
        self.assertIsNone(holder(self.server))
        with server_lock("lab:next", self.server) as info:
            self.assertEqual(info["purpose"], "lab:next")

    def test_unwritable_server_dir_falls_back_to_local_lock(self):
        """A read-only/foreign filesystem must not disable the lock entirely."""
        if hasattr(os, "geteuid") and os.geteuid() == 0:
            self.skipTest("root can write into a 0o500 directory")
        readonly = Path(self.tmp.name) / "readonly"
        readonly.mkdir()
        readonly.chmod(0o500)
        try:
            created = _lock_path(readonly)
            self.assertNotEqual(created.parent, readonly)
            self.assertEqual(created.parent, SCRIPTS.parent / ".local" / "locks")
        finally:
            readonly.chmod(0o700)


if __name__ == "__main__":
    unittest.main()
