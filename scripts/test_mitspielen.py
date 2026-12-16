import unittest

import mitspielen

START = ["java", "-Dfabric.dli.env=client", "-Dbody.lab=true", "-Xmx2G", "-cp", "a:b", "Main", "--username", "LabBot",
         "--width", "960", "--height", "540", "--quickPlayMultiplayer", "127.0.0.1:25571"]


class Befehl(unittest.TestCase):
    def test_own_server_and_name(self):
        befehl = mitspielen.client(START, "mc.example:25565", {"name": "Blockmate"})
        self.assertEqual("mc.example:25565", befehl[befehl.index("--quickPlayMultiplayer") + 1])
        self.assertEqual("Blockmate", befehl[befehl.index("--username") + 1])
        self.assertNotIn("-Dbody.lab=true", befehl)  # Laborbefehle gibt es nur im Labor
        self.assertNotIn("--accessToken", befehl)

    def test_with_account(self):
        befehl = mitspielen.client(START, "mc.example", {"name": "Echt", "uuid": "u-1", "access_token": "t"})
        self.assertEqual("Echt", befehl[befehl.index("--username") + 1])
        self.assertEqual(["--accessToken", "t", "--uuid", "u-1"], befehl[-4:])

    def test_the_lab_command_stays_as_it_is(self):
        vorher = list(START)
        mitspielen.client(START, "x", {"name": "y"})
        self.assertEqual(vorher, START)


if __name__ == "__main__":
    unittest.main()
