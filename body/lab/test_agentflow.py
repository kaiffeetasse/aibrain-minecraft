"""Offline tests for the env gate of the real-model agent lab (never calls a model)."""
import os
import unittest
from unittest import mock

import agentflow
from world import LabError


class Gate(unittest.TestCase):
    def test_default_is_closed_and_spends_no_tokens(self):
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("BLOCKMATE_AGENT_LAB", None)
            with self.assertRaises(LabError):
                agentflow.flow(None)

    def test_open_only_with_explicit_flag(self):
        with mock.patch.dict(os.environ, {"BLOCKMATE_AGENT_LAB": "0"}):
            with self.assertRaises(LabError):
                agentflow.gate()
        with mock.patch.dict(os.environ, {"BLOCKMATE_AGENT_LAB": "1"}):
            self.assertIsNone(agentflow.gate())


if __name__ == "__main__":
    unittest.main()
