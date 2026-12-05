"""Startup config regression checks: python scripts/test_common.py."""
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from common import ensure_window_config


class StartupConfigTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.save = Path(self.temp.name)
        self.config = self.save / "config.json"
        self.addCleanup(patch.stopall)
        patch("common.save_dir", return_value=self.save).start()
        self.probe = patch("common.subprocess.run").start()
        self.set_build("2026.10.3.1", "Stable", "stable-sha")

    def set_build(self, version, purpose, sha):
        self.probe.return_value = subprocess.CompletedProcess(
            [], 0, f"1.4.4.9+{version}|2026.10|{purpose.lower()}|{purpose}|{sha}|123\n")

    def read_config(self):
        return json.loads(self.config.read_text(encoding="utf-8"))

    def test_fresh_save_starts_without_welcome_or_mod_changes(self):
        self.assertTrue(ensure_window_config(Path("fake tML")))
        config = self.read_config()
        self.assertEqual(config["LastLaunchedTModLoaderVersion"], "2026.10.3.1")
        self.assertFalse(config["ShowNewUpdatedModsInfo"])
        self.assertTrue(config["SeenFirstLaunchModderWelcomeMessage"])
        self.assertFalse(config["AutoPause"])

    def test_existing_save_is_repaired_and_other_settings_survive(self):
        self.config.write_text(json.dumps({
            "ShowNewUpdatedModsInfo": True, "VolumeSound": 1,
            "LastLaunchedTModLoaderVersion": "0.0", "UnrelatedSetting": {"value": 42},
        }), encoding="utf-8-sig")
        self.assertTrue(ensure_window_config(Path("fake tML")))
        config = self.read_config()
        self.assertEqual(config["UnrelatedSetting"], {"value": 42})
        self.assertFalse(config["ShowNewUpdatedModsInfo"])
        self.assertEqual(config["VolumeSound"], 0)
        self.assertFalse(ensure_window_config(Path("fake tML")))

    def test_preview_upgrade_refreshes_version_and_commit_notices(self):
        ensure_window_config(Path("fake tML"))
        self.set_build("2026.11.1.2", "Preview", "new-sha")
        self.assertTrue(ensure_window_config(Path("fake tML")))
        config = self.read_config()
        self.assertEqual(config["LastLaunchedTModLoaderVersion"], "2026.11.1.2")
        self.assertEqual(config["LastPreviewFreezeNotificationSeen"], "2026.11")
        self.assertEqual(config["LastLaunchedTModLoaderAlphaSha"], "new-sha")

    def test_unrecognized_build_leaves_existing_config_untouched(self):
        original = '{"UnrelatedSetting": 42}'
        self.config.write_text(original, encoding="utf-8")
        self.probe.return_value.stdout = "1.4.4.9"
        with self.assertRaisesRegex(SystemExit, "Unrecognized tML build identifier"):
            ensure_window_config(Path("fake tML"))
        self.assertEqual(self.config.read_text(encoding="utf-8"), original)


if __name__ == "__main__":
    unittest.main()
