import unittest

import ende


class Count(unittest.TestCase):
    def test_reads_the_server_answer(self):
        self.assertEqual(ende.count("Test passed, count: 7"), 7)
        self.assertEqual(ende.count("Test failed"), 0)


if __name__ == "__main__":
    unittest.main()
