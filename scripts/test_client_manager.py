#!/usr/bin/env python3
"""Tests for the client manager (WEB-1). Run: python3 scripts/test_client_manager.py"""
from __future__ import annotations

import json
import os
import sys
import threading
import time
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import client_manager as cm  # noqa: E402

TOKEN = "test-token-123"


class ManagerServer:
    def __init__(self, tmpdir: Path, **overrides):
        argv = [
            "--port", "0",
            "--port-range", overrides.pop("port_range", "19800-19809"),
            "--max-clients", str(overrides.pop("max_clients", 2)),
            "--root", str(tmpdir / "connector"),
            "--instances", str(tmpdir / "instances"),
            "--memory", "1G",
            "--join-timeout", "5",
            "--display", ":99",
            "--allow-private",
            "--launcher", f"{sys.executable} {Path(__file__).resolve().parent / 'fake_connector_launcher.py'}",
        ]
        self.config = cm.parse_args(argv)
        self.manager = cm.Manager(self.config)
        cm.Handler.manager = self.manager
        cm.Handler.token = TOKEN
        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), cm.Handler)
        self.httpd.daemon_threads = True
        self.port = self.httpd.server_address[1]
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()

    def request(self, method: str, path: str, body: dict | None = None, token: str | None = TOKEN):
        data = json.dumps(body).encode() if body is not None else None
        request = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", data=data, method=method)
        request.add_header("content-type", "application/json")
        if token:
            request.add_header("authorization", f"Bearer {token}")
        try:
            with urllib.request.urlopen(request, timeout=5) as response:
                return response.status, json.loads(response.read() or b"{}")
        except urllib.error.HTTPError as exc:
            return exc.code, json.loads(exc.read() or b"{}")

    def wait_for(self, client_id: str, status: str, timeout: float = 15.0) -> dict:
        deadline = time.time() + timeout
        while time.time() < deadline:
            self.manager.tick()
            code, body = self.request("GET", f"/clients/{client_id}")
            if code == 200 and body["status"] == status:
                return body
            time.sleep(0.2)
        raise AssertionError(f"{client_id} never reached {status}: {body}")

    def close(self):
        self.manager.shutdown()
        self.httpd.shutdown()
        self.httpd.server_close()


class ClientManagerTest(unittest.TestCase):
    def setUp(self):
        import tempfile

        self.tmp = Path(tempfile.mkdtemp(prefix="cm-test-"))
        (self.tmp / "connector" / "client" / "mods").mkdir(parents=True)
        os.environ.pop("FAKE_MODE", None)
        self.server = ManagerServer(self.tmp)

    def tearDown(self):
        self.server.close()

    def test_health_without_token_and_401_elsewhere(self):
        code, body = self.server.request("GET", "/health", token=None)
        self.assertEqual(code, 200)
        self.assertTrue(body["ok"])
        self.assertNotIn("clients", body)
        code, body = self.server.request("GET", "/clients", token=None)
        self.assertEqual((code, body["error"]), (401, "unauthorized"))
        code, body = self.server.request("GET", "/clients", token="wrong")
        self.assertEqual(code, 401)

    def test_invalid_username_and_server(self):
        code, body = self.server.request("POST", "/clients", {"server": "127.0.0.1:25565", "username": "ab"})
        self.assertEqual((code, body["error"]), (400, "invalid_username"))
        code, body = self.server.request("POST", "/clients", {"server": "bad host!", "username": "bot1"})
        self.assertEqual((code, body["error"]), (400, "invalid_server"))
        self.assertEqual(self.server.manager.list(), [])

    def test_create_reaches_online_and_proxies_state(self):
        code, body = self.server.request("POST", "/clients", {"server": "127.0.0.1:25565", "username": "poolbot"})
        self.assertEqual(code, 201, body)
        self.assertEqual(body["status"], "starting")
        self.assertIsNone(body["errorCode"])
        client = self.server.wait_for(body["id"], "online")
        self.assertEqual(client["lastState"]["pos"], [10.5, 64.0, -3.25])
        self.assertIsNotNone(client["onlineAt"])
        code, state = self.server.request("GET", f"/clients/{body['id']}/api/state")
        self.assertEqual(code, 200)
        self.assertTrue(state["inGame"])
        self.assertEqual(self.server.manager.list()[0].status, "online")

    def test_duplicate_and_pool_full(self):
        code, first = self.server.request("POST", "/clients", {"server": "127.0.0.1:25565", "username": "bot1"})
        self.assertEqual(code, 201)
        code, body = self.server.request("POST", "/clients", {"server": "127.0.0.1:25565", "username": "BOT1"})
        self.assertEqual((code, body["error"]), (409, "duplicate_session"))
        code, second = self.server.request("POST", "/clients", {"server": "127.0.0.1:25566", "username": "bot2"})
        self.assertEqual(code, 201)
        code, body = self.server.request("POST", "/clients", {"server": "127.0.0.1:25567", "username": "bot3"})
        self.assertEqual((code, body["error"]), (409, "pool_full"))

    def test_whitelist_kick_fails_and_frees_port(self):
        os.environ["FAKE_MODE"] = "whitelist"
        code, body = self.server.request("POST", "/clients", {"server": "127.0.0.1:25565", "username": "bot1"})
        self.assertEqual(code, 201, body)
        client = self.server.wait_for(body["id"], "failed")
        self.assertEqual(client["errorCode"], "whitelist")
        # Der echte Disconnect-Grund des Servers (CON-8) ist hilfreicher als der
        # generische ERROR_TEXT; der Code bleibt die stabile Klassifikation.
        self.assertIn("white-listed", client["error"])
        self.assertIsNone(self.server.manager.clients[body["id"]].pid)
        os.environ["FAKE_MODE"] = "online"
        code, again = self.server.request("POST", "/clients", {"server": "127.0.0.1:25565", "username": "bot2"})
        self.assertEqual(code, 201)
        self.assertEqual(again["port"], body["port"])

    def test_join_timeout(self):
        os.environ["FAKE_MODE"] = "never"
        self.server.manager.config.join_timeout = 0.5
        code, body = self.server.request("POST", "/clients", {"server": "127.0.0.1:25565", "username": "bot1"})
        self.assertEqual(code, 201)
        client = self.server.wait_for(body["id"], "failed")
        self.assertEqual(client["errorCode"], "join_timeout")

    def test_delete_stops_and_frees_port(self):
        code, body = self.server.request("POST", "/clients", {"server": "127.0.0.1:25565", "username": "bot1"})
        self.server.wait_for(body["id"], "online")
        code, stopped = self.server.request("DELETE", f"/clients/{body['id']}")
        self.assertEqual((code, stopped["status"]), (202, "stopped"))
        self.assertIsNone(self.server.manager.clients[body["id"]].pid)
        self.assertEqual(self.server.manager.pool.free, 10)
        code, logs = self.server.request("GET", f"/clients/{body['id']}/logs?tail=5")
        self.assertEqual(code, 200)
        self.assertIn("starting", "\n".join(logs["lines"]))

    def test_private_target_rejected(self):
        self.server.close()
        self.server = ManagerServer(self.tmp)
        self.server.manager.config.allow_private = False
        code, body = self.server.request("POST", "/clients", {"server": "127.0.0.1:25565", "username": "bot1"})
        self.assertEqual((code, body["error"]), (403, "target_not_allowed"))

    def test_crash_is_reported(self):
        os.environ["FAKE_MODE"] = "crash"
        code, body = self.server.request("POST", "/clients", {"server": "127.0.0.1:25565", "username": "bot1"})
        self.assertEqual(code, 201)
        client = self.server.wait_for(body["id"], "failed")
        self.assertEqual(client["errorCode"], "crashed")

    def test_classify_log(self):
        self.assertEqual(cm.classify_log("You are not white-listed on this server!"), "whitelist")
        self.assertEqual(cm.classify_log("Failed to verify username!"), "online_mode")
        self.assertEqual(cm.classify_log("java.net.ConnectException: Connection refused"), "unreachable")
        self.assertIsNone(cm.classify_log("[Render thread/INFO]: Loaded 42 mods"))


class RestartTest(unittest.TestCase):
    def test_adopts_running_client_and_can_stop_it(self):
        import subprocess
        import tempfile

        tmp = Path(tempfile.mkdtemp(prefix="cm-adopt-"))
        (tmp / "connector").mkdir()
        fake = subprocess.Popen(
            [sys.executable, "-c", "import time; time.sleep(60)", "-Dconnector.port=19700", "KnotClient"],
            start_new_session=True,
        )
        try:
            registry = tmp / "instances" / "registry.json"
            registry.parent.mkdir(parents=True)
            registry.write_text(
                json.dumps(
                    {
                        "clients": [
                            {
                                "id": "c-deadbeef",
                                "server": "127.0.0.1:25565",
                                "username": "bot1",
                                "port": 19700,
                                "pid": fake.pid,
                                "status": "online",
                                "created_at": "2026-12-08T10:00:00Z",
                                "online_at": "2026-12-08T10:00:30Z",
                            }
                        ]
                    }
                )
            )
            config = cm.parse_args(
                [
                    "--port-range", "19700-19709",
                    "--root", str(tmp / "connector"),
                    "--instances", str(tmp / "instances"),
                    "--allow-private",
                ]
            )
            manager = cm.Manager(config)
            self.assertIn("c-deadbeef", manager.clients)
            self.assertEqual(manager.clients["c-deadbeef"].status, "online")
            self.assertEqual(manager.pool.free, 9)
            manager.stop("c-deadbeef")
            self.assertFalse(cm.Manager._alive(fake.pid))
            self.assertEqual(manager.pool.free, 10)
        finally:
            if fake.poll() is None:
                fake.kill()


class ValidationTest(unittest.TestCase):
    def test_private_ranges(self):
        for address in ["127.0.0.1", "10.1.2.3", "192.168.0.9", "172.16.4.4", "169.254.1.1", "100.64.0.1", "fc00::1", "::1"]:
            self.assertTrue(cm.is_private(address), address)
        for address in ["1.1.1.1", "93.184.216.34", "2606:4700::1111"]:
            self.assertFalse(cm.is_private(address), address)

    def test_port_pool(self):
        pool = cm.PortPool(19900, 19901)
        first = pool.allocate()
        second = pool.allocate()
        self.assertIsNotNone(first)
        self.assertIsNotNone(second)
        self.assertIsNone(pool.allocate())
        pool.release(first)
        self.assertEqual(pool.allocate(), first)


if __name__ == "__main__":
    unittest.main(verbosity=2)
