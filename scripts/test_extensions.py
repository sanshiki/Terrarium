import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from observations import matching, summarize
from project import load_project
from validators import run_validators


class ProjectTests(unittest.TestCase):
    def test_no_consumer_needs_no_manifest_or_adapter(self):
        self.assertEqual(load_project(None), ([], {}))

    def test_adapter_paths_resolve_from_manifest_and_deduplicate(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            adapter = root / 'TerrariumTests' / 'Adapter'
            adapter.mkdir(parents=True)
            (adapter / 'build.txt').write_text('version = 0.1')
            (adapter.parent / 'terrarium.json').write_text(json.dumps({'test_mods': ['Adapter', 'Adapter'],
                                                                    'environment': {'TEST_OPTION': 'value'}}))
            self.assertEqual(load_project(root), ([adapter.resolve()], {'TEST_OPTION': 'value'}))

    def test_missing_adapter_fails_before_launch(self):
        with tempfile.TemporaryDirectory() as temp:
            with self.assertRaises(ValueError): load_project(None, [Path(temp)])

    def test_non_string_environment_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / 'TerrariumTests').mkdir()
            (root / 'TerrariumTests/terrarium.json').write_text('{"environment":{"X":12}}')
            with self.assertRaises(ValueError): load_project(root)


class ObservationTests(unittest.TestCase):
    def test_same_identity_from_two_owners_is_not_merged(self):
        rows = [dict(owner=owner, identity=1, frame=frame, x=x, y=0)
                for owner, frame, x in [(0, 1, 0), (1, 1, 1000), (0, 2, 3), (1, 2, 1004)]]
        result = summarize(rows)
        self.assertEqual(result['active_intervals'], 2)
        self.assertEqual(result['max_step_pixels'], 4)
        self.assertEqual(result['max_simultaneous_owners'], 2)
        self.assertEqual(result['motion_pixels'], 4)

    def test_missing_frames_start_a_new_interval(self):
        rows = [dict(owner=0, identity=1, frame=f, x=0, y=0) for f in (1, 3)]
        self.assertEqual(summarize(rows)['active_intervals'], 2)

    def test_ambiguous_short_names_require_qualification(self):
        with self.assertRaises(ValueError): matching({'A/Shot': {}, 'B/Shot': {}}, 'Shot')

    def test_nonfinite_samples_fail_validation(self):
        self.assertFalse(summarize([dict(owner=0, identity=1, frame=1, x=float('nan'), y=0)])['finite'])


class ValidatorTests(unittest.TestCase):
    def check_report(self, report, code=0):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            if report is not None: (root / 'validator-0.json').write_text(json.dumps(report))
            with patch('validators.subprocess.run', return_value=subprocess.CompletedProcess([], code)):
                return run_validators(root, [root / 'external.py'], 30)

    def test_missing_report_fails(self): self.assertFalse(self.check_report(None)[0][1])
    def test_empty_report_fails(self): self.assertFalse(self.check_report({'checks': []})[0][1])
    def test_string_booleans_fail(self): self.assertFalse(self.check_report({'checks': [['bad', 'true']]})[0][1])
    def test_process_error_cannot_be_hidden_by_green_report(self):
        self.assertFalse(self.check_report({'checks': [['declared', True]]}, 2)[-1][1])
    def test_external_failure_is_preserved(self):
        self.assertFalse(self.check_report({'checks': [['declared', False]]}, 1)[0][1])


if __name__ == '__main__': unittest.main()
