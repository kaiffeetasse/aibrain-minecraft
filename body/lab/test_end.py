import unittest

import end


class Count(unittest.TestCase):
    def test_reads_the_server_answer(self):
        self.assertEqual(end.count("Test passed, count: 7"), 7)
        self.assertEqual(end.count("Test failed"), 0)


if __name__ == "__main__":
    unittest.main()
