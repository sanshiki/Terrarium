import json
from pathlib import Path
import tempfile
import unittest

from run_multiplayer import read_client_result, read_checkpoint


class ClientResultTests(unittest.TestCase):
    def test_missing_second_result_never_passes(self):
        with tempfile.TemporaryDirectory() as temp:
            with self.assertRaises(RuntimeError):
                read_client_result(Path(temp) / "result.json", 0)

    def test_failed_scenario_remains_failed(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "result.json"
            path.write_text(json.dumps({"success": False, "asserts": []}))
            self.assertIs(read_client_result(path, 0)["success"], False)

    def test_nonzero_exit_never_passes(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "result.json"
            path.write_text(json.dumps({"success": True}))
            with self.assertRaises(RuntimeError):
                read_client_result(path, 1)

    def test_missing_success_is_invalid(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "result.json"
            path.write_text("{}")
            with self.assertRaises(ValueError):
                read_client_result(path, 0)


class CheckpointTests(unittest.TestCase):
    def test_only_incomplete_passing_checkpoint_can_gate_a_disconnect(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "gate.json"
            valid = dict(checkpoint="gate", completed=False, success=True, asserts=[dict(passed=True)], errors=[])
            path.write_text(json.dumps(valid))
            self.assertEqual(read_checkpoint(path, "gate"), valid)
            for change in [dict(completed=True), dict(checkpoint="other"), dict(success=False),
                           dict(asserts=[]), dict(asserts=[dict(passed=False)]), dict(errors=["failed"])]:
                path.write_text(json.dumps(dict(valid, **change)))
                with self.subTest(change=change):
                    with self.assertRaises(ValueError):
                        read_checkpoint(path, "gate")


if __name__ == "__main__":
    unittest.main()
