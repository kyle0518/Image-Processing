import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import cv2
import numpy as np

from build_gallery import build
from HW5.HW5 import process as rotate
from HW7.HW7 import process as noise


class GalleryTests(unittest.TestCase):
    def test_only_synthetic_results_and_browser_files_are_published(self):
        with TemporaryDirectory() as directory:
            target = Path(directory) / "dist"
            build(target)
            self.assertEqual({file.name for file in target.iterdir()}, {
                "index.html", "style.css", "gallery.js", "editor.js", "filters.js", "source.png", "gray.png",
                "mean.png", "binary.png", "four.png", "equalized.png", "sharpened.png",
                "rotated.png", "noisy.png",
            })
            source = cv2.imread(str(target / "source.png"))
            self.assertEqual(source.shape, (432, 720, 3))
            opts = argparse.Namespace(angle=30, expand=False, sigma=24, seed=7)
            for filename, expected in (("rotated.png", rotate(source, opts)["bilinear"]),
                                       ("noisy.png", noise(source, opts)["noisy"])):
                np.testing.assert_array_equal(cv2.imread(str(target / filename), 0), expected)
            with self.assertRaises(ValueError):
                build(target)
