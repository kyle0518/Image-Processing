import argparse
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import cv2
import numpy as np

from build_gallery import build
from imageops.rotate import process as rotate
from imageops.noise import process as noise


class GalleryTests(unittest.TestCase):
    def test_only_demo_sample_chart_results_and_browser_assets_are_published(self):
        with TemporaryDirectory() as directory:
            target = Path(directory) / "dist"
            build(target)
            self.assertEqual({file.name for file in target.iterdir()}, {
                "index.html", "style.css", "gallery.js", "editor.js", "filters.js", "source.png", "gray.png",
                "editor-sample.png",
                "mean.png", "binary.png", "four.png", "equalized.png", "sharpened.png",
                "rotated.png", "noisy.png",
            })
            sample = target / "editor-sample.png"
            original = Path(__file__).resolve().parents[1] / "gallery" / sample.name
            self.assertEqual(sample.read_bytes(), original.read_bytes())
            # The approved transparent sample has no metadata chunks. Any change
            # to a file exposed on the public site should be reviewed explicitly.
            self.assertEqual(sha256(sample.read_bytes()).hexdigest(),
                             "91e7b893725e9c1bf25b5d3821dd3c6983df1e53db5bba57bc9704966a67551e")
            editor = cv2.imread(str(sample), cv2.IMREAD_UNCHANGED)
            self.assertEqual(editor.shape, (720, 359, 4))
            self.assertEqual((int(editor[..., 3].min()), int(editor[..., 3].max())), (0, 255))
            source = cv2.imread(str(target / "source.png"))
            self.assertEqual(source.shape, (432, 720, 3))
            opts = argparse.Namespace(angle=30, expand=False, sigma=24, seed=7)
            for filename, expected in (("rotated.png", rotate(source, opts)["bilinear"]),
                                       ("noisy.png", noise(source, opts)["noisy"])):
                np.testing.assert_array_equal(cv2.imread(str(target / filename), 0), expected)
            with self.assertRaises(ValueError):
                build(target)
