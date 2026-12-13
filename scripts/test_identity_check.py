import unittest
from unittest import mock

import identity_check


class UuidTest(unittest.TestCase):
    def test_ints_to_offline_uuid(self):
        raw = "SuperAnii has the following entity data: [I; 779374342, -684311295, -1808728868, 1578793556]"
        self.assertEqual(identity_check.uuid_from_ints(raw),
                         "2e744f06-d736-3d01-9430-fcdc5e1a7a54")

    def test_no_uuid(self):
        self.assertIsNone(identity_check.uuid_from_ints("No entity was found"))

    def test_match_ist_ok(self):
        pin = {"name": "SuperAnii", "uuid": "2e744f06-d736-3d01-9430-fcdc5e1a7a54"}
        with mock.patch.object(identity_check, "pin", return_value=pin), \
                mock.patch.object(identity_check, "live_uuid", return_value=pin["uuid"]), \
                mock.patch("sys.argv", ["identity_check.py"]), mock.patch("builtins.print"):
            self.assertEqual(identity_check.main(), 0)

    def test_wechsel_ist_rot(self):
        pin = {"name": "SuperAnii", "uuid": "2e744f06-d736-3d01-9430-fcdc5e1a7a54"}
        argv = ["identity_check.py"]
        with mock.patch.object(identity_check, "pin", return_value=pin), \
                mock.patch.object(identity_check, "live_uuid", return_value="e406b8b1-8dfa-4ef9-8fac-ef69ffcfde5b"), \
                mock.patch("sys.argv", argv), mock.patch("builtins.print"):
            self.assertEqual(identity_check.main(), 1)

    def test_wechsel_mit_log_flag_ist_gruen(self):
        pin = {"name": "SuperAnii", "uuid": "2e744f06-d736-3d01-9430-fcdc5e1a7a54"}
        with mock.patch.object(identity_check, "pin", return_value=pin), \
                mock.patch.object(identity_check, "live_uuid", return_value="e406b8b1-8dfa-4ef9-8fac-ef69ffcfde5b"), \
                mock.patch("sys.argv", ["identity_check.py", "--log"]), mock.patch("builtins.print"):
            self.assertEqual(identity_check.main(), 0)

    def test_kein_spieler_ist_gelb(self):
        pin = {"name": "SuperAnii", "uuid": "2e744f06-d736-3d01-9430-fcdc5e1a7a54"}
        with mock.patch.object(identity_check, "pin", return_value=pin), \
                mock.patch.object(identity_check, "live_uuid", return_value=None), \
                mock.patch("sys.argv", ["identity_check.py"]), mock.patch("builtins.print"):
            self.assertEqual(identity_check.main(), 3)


if __name__ == "__main__":
    unittest.main()
