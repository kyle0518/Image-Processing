import csv
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

import cv2
import numpy as np


ROOT = Path(__file__).resolve().parents[1]
LAB = ROOT / "image_lab.py"


class CommandTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.cwd = Path(temp.name)
        self.image = self.cwd / "測試 檔.png"
        self.data = np.arange(5 * 9 * 4, dtype=np.uint8).reshape(5, 9, 4)
        cv2.imencode(".png", self.data)[1].tofile(self.image)

    def command(self, *args, ok=True, stdin=""):
        result = subprocess.run([sys.executable, *map(str, args)], cwd=self.cwd,
                                capture_output=True, text=True, timeout=45, input=stdin,
                                env={**os.environ, "MPLBACKEND": "Agg"})
        self.assertEqual(result.returncode, 0 if ok else 2, result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        return result

    def test_all_and_original_entrypoints_produce_the_same_pixels(self):
        self.command(LAB, "all", self.image, "-o", "batch", "--ascii-width", 16, "--compare")
        for n in (1, 2, 3, 4, 5, 7):
            lesson = f"hw{n}"
            script = ROOT / lesson.upper() / f"HW{n}.py"
            self.command(script, self.image, "-o", "individual")
            batch = self.cwd / "batch" / lesson
            individual = self.cwd / "individual" / lesson
            report = json.loads((individual / "report.json").read_text())
            for key, shape in report["images"].items():
                filename = key + ".png"
                self.assertEqual((individual / filename).read_bytes(), (batch / filename).read_bytes())
                pixels = cv2.imread(str(batch / filename), cv2.IMREAD_UNCHANGED)
                self.assertEqual(list(pixels.shape), shape)
            if n in (3, 7):
                with (batch / "histogram.csv").open() as file:
                    rows = list(csv.reader(file))
                self.assertEqual(len(rows), 257)
                for col in (1, 2):
                    self.assertEqual(sum(int(row[col]) for row in rows[1:]), 45)
        self.assertTrue((self.cwd / "batch/hw4/average_k3.png").is_file())
        self.assertEqual(len((self.cwd / "batch/hw2/preview.txt").read_text().splitlines()[0]), 16)

    def test_default_samples_work_from_another_directory(self):
        self.command(ROOT / "HW5/HW5.py", "--angle", 90, "-o", "samples")
        self.command(ROOT / "HW7/HW7.py", "--sigma", 0, "-o", "samples")
        self.assertEqual(cv2.imread(str(self.cwd / "samples/hw5/neighbor.png"), 0).shape, (500, 500))
        self.assertTrue(np.all(cv2.imread(str(self.cwd / "samples/hw7/noisy.png"), 0) == 100))

    def test_noninteractive_preview_and_original_prompt(self):
        self.command(LAB, "all", self.image, "--show")
        result = self.command(ROOT / "HW1/HW1.py", stdin=str(self.image) + "\n")
        self.assertIn("Please enter", result.stdout)

    def test_errors_are_actionable_and_inputs_are_never_overwritten(self):
        broken = self.cwd / "bad.png"
        broken.write_bytes(b"not an image")
        raw = self.cwd / "16.png"
        cv2.imencode(".png", np.ones((2, 2), np.uint16))[1].tofile(raw)
        for args in (("hw1", broken), ("hw1", "gone.jpg"), ("hw1", raw),
                     ("hw4", self.image, "--kernel-size", "2"),
                     ("hw5", self.image, "--angle", "nan"),
                     ("hw7", "--seed", "-1"), ("all", self.image, "--sigma", "-1")):
            self.command(LAB, *args, "-o", "bad", ok=False)
        self.assertFalse((self.cwd / "bad").exists())
        self.command(LAB, "hw1", self.image, "-o", "out")
        conflict = self.command(LAB, "hw1", self.image, "-o", "out", ok=False)
        self.assertIn("--overwrite", conflict.stderr)
        self.command(LAB, "hw1", self.image, "-o", "out", "--overwrite")
        original = self.cwd / "out/hw1/grayscale.png"
        before = original.read_bytes()
        self.command(LAB, "hw1", original, "-o", "out", "--overwrite", ok=False)
        self.assertEqual(original.read_bytes(), before)

    def test_descriptive_commands_keep_legacy_outputs_reproducible(self):
        names = ("grayscale", "dither", "equalize", "sharpen", "rotate", "noise")
        self.command(LAB, "batch", self.image, "-o", "features")
        self.command(LAB, "all", self.image, "-o", "legacy")
        for n, name in zip((1, 2, 3, 4, 5, 7), names):
            old = self.cwd / "legacy" / f"hw{n}"
            new = self.cwd / "features" / name
            self.assertTrue((new / "report.json").is_file())
            for file in old.glob("*.png"):
                self.assertEqual(file.read_bytes(), (new / file.name).read_bytes())
        for mode in ("median", "average"):
            folder = self.cwd / ("features" if mode == "median" else "mean")
            if mode == "average":
                self.command(LAB, "batch", self.image, "-o", folder, "--filter", mode)
            self.command(LAB, "denoise", self.image, "-o", mode, "--filter", mode)
            result = (folder / "denoise/denoised.png").read_bytes()
            self.assertEqual(result, (folder / "sharpen" / (mode + ".png")).read_bytes())
            self.assertEqual(result, (self.cwd / mode / "denoise/denoised.png").read_bytes())
        self.command(LAB, "denoise", self.image, "--kernel-size", 3, "-o", "one")
        result = cv2.imread(str(self.cwd / "one/denoise/denoised.png"))
        np.testing.assert_array_equal(result, cv2.medianBlur(self.data[..., :3], 3))

    def test_named_sample_needs_no_repository_photo(self):
        self.command(LAB, "rotate", "--sample", "--angle", 90, "--expand", "-o", "named")
        out = self.cwd / "named/rotate/bilinear.png"
        self.assertEqual(cv2.imread(str(out), 0).shape, (720, 432))
        self.command(LAB, "rotate", self.image, "--sample", "-o", "bad", ok=False)
        self.command(LAB, "denoise", "--kernel-size", 2, "--sample", "-o", "bad", ok=False)
        self.assertFalse((self.cwd / "bad").exists())
