"""Exact ASCII text geometry, transparent pixels and both public CLI paths."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

import cv2
import numpy as np

from imageops.dither import render_ascii


ROOT = Path(__file__).resolve().parents[1]
LAB = ROOT / "image_lab.py"
DITHER = ROOT / "02-ordered-dithering/dither.py"


class TextArtTests(unittest.TestCase):
    def setUp(self):
        self.pixels = np.array([[[0, 0, 0, 255], [255, 255, 255, 255],
                                 [0, 0, 0, 128], [255, 255, 255, 0]]], dtype=np.uint8)

    def test_area_weighting_transparency_and_ordered_thresholds(self):
        old = self.pixels.copy()
        self.assertEqual(render_ascii(self.pixels, 4, 1, ramp=" #"), "# # ")
        self.assertEqual(render_ascii(self.pixels, 4, 1, ramp=" #", background="black"), " #  ")
        self.assertEqual(render_ascii(self.pixels, 4, 1, ramp=" #", invert=True), " # #")
        np.testing.assert_array_equal(self.pixels, old)
        edge = np.array([[0, 255]], np.uint8)
        self.assertEqual(render_ascii(edge, 3, 1, ramp=" .#"), "#. ")
        field = np.array([[128]], np.uint8)
        self.assertEqual(render_ascii(field, 4, 4, ramp=" #", bayer=True), "# # \n # #\n# # \n # #")
        self.assertEqual(render_ascii(field, 4, 4, ramp=" #"), "    \n    \n    \n    ")

    def test_auto_grid_and_custom_sizes(self):
        image = np.zeros((2, 3), np.uint8)
        self.assertEqual(render_ascii(image, 9).count("\n") + 1, 3)
        for w, h in ((1, 1), (512, 2), (3, 512), (37, 19), (512, 512)):
            rows = render_ascii(image, w, h).split("\n")
            self.assertEqual(len(rows), h)
            self.assertTrue(all(len(row) == w for row in rows))
        for bad in (dict(columns=0), dict(columns=513), dict(rows=0), dict(rows=513),
                    dict(rows=1.5), dict(ramp="aa"), dict(ramp="x\n"), dict(ramp=" .漢"),
                    dict(background="blue")):
            with self.assertRaises(ValueError):
                render_ascii(image, **bad)
        with self.assertRaisesRegex(ValueError, "auto rows"):
            render_ascii(np.zeros((3, 1), np.uint8), 512)

    def test_file_stdout_and_direct_script_keep_rectangular_text(self):
        with TemporaryDirectory() as directory:
            cwd = Path(directory)
            source = cwd / "alpha.png"
            cv2.imencode(".png", self.pixels)[1].tofile(source)
            def run(*argv, ok=True):
                result = subprocess.run([sys.executable, *map(str, argv)], cwd=cwd,
                                        capture_output=True, timeout=30)
                self.assertEqual(result.returncode, 0 if ok else 2, result.stderr)
                self.assertNotIn(b"Traceback", result.stderr)
                return result.stdout

            opts = (source, "--format", "ascii", "--ascii-width", 4, "--ascii-height", 1, "--ramp", " #")
            self.assertEqual(run(LAB, "dither", *opts), b"# # ")
            self.assertEqual(run(DITHER, *opts, "--background", "black"), b" #  ")
            run(LAB, "hw2", *opts, "-o", "old")
            self.assertEqual((cwd / "old/hw2/preview.txt").read_bytes(), b"# # ")
            for width, height in ((193, 3), (3, 111), (37, 19)):
                params = (source, "--format", "ascii", "--columns", width,
                          "--rows", height, "--invert", "--bayer")
                folder = cwd / str(width)
                run(DITHER, *params, "-o", folder)
                saved = folder / "dither"
                self.assertEqual({p.name for p in saved.iterdir()}, {"preview.txt", "report.json"})
                output = (saved / "preview.txt").read_bytes()
                expected = render_ascii(self.pixels, width, height, invert=True, bayer=True).encode("ascii")
                self.assertEqual(output, expected)
                report = json.loads((saved / "report.json").read_text())
                self.assertEqual((report["columns"], report["rows"]), (width, height))
            for extra in (("--format", "ascii", "--rows", 0), ("--format", "ascii", "--show"),
                          ("--ramp", " #"), ("--format", "ascii", "--ascii-width", 513)):
                run(LAB, "dither", source, *extra, "-o", "bad", ok=False)
            self.assertFalse((cwd / "bad").exists())
