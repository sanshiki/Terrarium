"""Artifact regression checks: python scripts/test_run.py."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image, ImageDraw

from run import make_artifacts


class ArtifactTests(unittest.TestCase):
    def test_sampled_labels_match_png_names_even_with_gaps(self):
        with tempfile.TemporaryDirectory() as temp:
            run = Path(temp)
            frames = run / "frames"
            frames.mkdir()
            for index in list(range(39)) + [99]:
                Image.new("RGB", (64, 36), (index, 40, 80)).save(frames / f"{index:04}.png")

            labels = []
            original_text = ImageDraw.ImageDraw.text

            def draw_text(draw, xy, text, *args, **kwargs):
                labels.append(text)
                return original_text(draw, xy, text, *args, **kwargs)

            with patch.object(ImageDraw.ImageDraw, "text", draw_text):
                make_artifacts(run)

            selected = [0, 4, 7, 11, 14, 18, 21, 25, 28, 32, 35, 99]
            self.assertEqual(labels, [f"f{index:04}" for index in selected])
            with Image.open(run / "contact_sheet.png") as sheet:
                self.assertEqual(sheet.size, (1440, 1208))
                for tile, index in enumerate(selected):
                    x, y = (tile % 3) * 480, (tile // 3) * 302
                    self.assertEqual(sheet.getpixel((x + 240, y + 135)), (index, 40, 80))
                    badge = sheet.crop((x, y + 270, x + 480, y + 302))
                    self.assertIsNotNone(badge.getbbox(), f"label missing on tile {tile}")
            self.assertTrue((run / "anim.gif").exists())

    def test_single_frame_has_label_and_leaves_unused_cells_empty(self):
        with tempfile.TemporaryDirectory() as temp:
            run = Path(temp)
            (run / "frames").mkdir()
            Image.new("RGB", (64, 36), "red").save(run / "frames" / "0035.png")
            make_artifacts(run)
            with Image.open(run / "contact_sheet.png") as sheet:
                self.assertEqual(sheet.size, (1440, 302))
                self.assertIsNotNone(sheet.crop((0, 270, 480, 302)).getbbox())
                self.assertIsNone(sheet.crop((480, 0, 1440, 302)).getbbox())

    def test_no_frames_skips_artifacts(self):
        with tempfile.TemporaryDirectory() as temp:
            run = Path(temp)
            make_artifacts(run)
            self.assertFalse((run / "contact_sheet.png").exists())
            self.assertFalse((run / "anim.gif").exists())


if __name__ == "__main__":
    unittest.main()
