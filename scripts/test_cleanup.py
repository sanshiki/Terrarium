"""Retention safety and policy regressions: python scripts/test_cleanup.py."""
import os
import subprocess
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from cleanup import Policy, cleanup_runs, is_link, plan_cleanup


class CleanupTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve() / "runs"
        self.root.mkdir()

    def run_dir(self, index, size=100, complete=True, age=0):
        path = self.root / f"20260101-{index:06}"
        path.mkdir()
        (path / "frames").mkdir()
        (path / "frames" / "0000.png").write_bytes(b"x" * size)
        if complete:
            (path / "summary.md").touch()
        timestamp = time.time() - age * 86400
        for item in [*path.rglob("*"), path]:
            os.utime(item, (timestamp, timestamp))
        return path

    def test_preview_then_count_cleanup_preserves_newest_and_unrelated_files(self):
        runs = [self.run_dir(i) for i in range(4)]
        (self.root / "notes").mkdir()
        (self.root / "notes" / "important.txt").write_text("keep")
        policy = Policy(2, 0, 0)
        self.assertEqual(cleanup_runs(self.root, policy, report=lambda s: None), (2, 200))
        self.assertTrue(all(p.exists() for p in runs))
        self.assertEqual(cleanup_runs(self.root, policy, apply=True, report=lambda s: None), (2, 200))
        self.assertEqual([p.exists() for p in runs], [False, False, True, True])
        self.assertTrue((self.root / "notes" / "important.txt").exists())

    def test_size_and_age_limits_work_independently(self):
        runs = [self.run_dir(i, age=10 if i == 0 else 0) for i in range(3)]
        self.assertEqual([e.path for e in plan_cleanup(self.root, Policy(0, 200, 0))[1]], runs[:1])
        self.assertEqual([e.path for e in plan_cleanup(self.root, Policy(0, 0, 7))[1]], runs[:1])
        self.assertEqual(plan_cleanup(self.root, Policy(0, 0, 0))[1], [])

    def test_pin_current_and_unfinished_are_protected_but_stale_abandoned_run_is_removed(self):
        pinned = self.run_dir(0)
        (pinned / ".keep").touch()
        active = self.run_dir(1, complete=False)
        abandoned = self.run_dir(2, complete=False, age=2)
        current = self.run_dir(3)
        newest = self.run_dir(4)
        entries, delete = plan_cleanup(self.root, Policy(1, 1, 0), protect=[current])
        self.assertEqual([e.path for e in delete], [abandoned])
        self.assertEqual({e.path for e in entries if e.protected}, {pinned, active, current, newest})

    def link(self, target, link):
        try:
            link.symlink_to(target, target_is_directory=True)
        except OSError:
            if os.name != "nt":
                raise
            result = subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(target)],
                                    capture_output=True)
            self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(is_link(link))
        self.addCleanup(lambda: os.rmdir(link) if link.exists() and not link.is_symlink()
                        else link.unlink(missing_ok=True))

    def test_latest_junction_and_nested_external_links_are_never_traversed_or_deleted(self):
        latest_target = self.run_dir(0)
        nested = self.run_dir(1)
        self.run_dir(2)
        external = Path(self.temp.name) / "external"
        external.mkdir()
        (external / "precious.txt").write_text("keep")
        self.link(latest_target, self.root / "latest")
        self.link(external, nested / "external")
        self.link(external, self.root / "20260101-000003")
        self.assertEqual(cleanup_runs(self.root, Policy(1, 1, 0), apply=True,
                                      report=lambda s: None), (0, 0))
        self.assertTrue((external / "precious.txt").exists())
        self.assertTrue(latest_target.exists())

    def test_deletion_failure_keeps_remaining_candidates_and_reports_error(self):
        self.run_dir(0)
        self.run_dir(1)
        messages = []
        with patch("cleanup.shutil.rmtree", side_effect=PermissionError("locked")):
            self.assertEqual(cleanup_runs(self.root, Policy(1, 0, 0), apply=True,
                                          report=messages.append), (0, 0))
        self.assertTrue(any("locked" in m for m in messages))

    def test_missing_root_is_empty(self):
        self.assertEqual(plan_cleanup(self.root / "missing", Policy()), ([], []))


if __name__ == "__main__":
    unittest.main()
