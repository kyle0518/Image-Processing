import unittest

import cv2
import numpy as np

from HW1.HW1 import rgb2grayscale
from HW2.HW2 import BINARY, FOUR_LEVEL, ascii_art, ordered_dither
from HW3.HW3 import equalize, is_grayscale
from HW4.HW4 import unsharp_masking
from HW5.HW5 import rotate, rotation_geometry
from HW7.HW7 import zero_mean_gaussian_noise
from image_lab import histogram


class AlgorithmTests(unittest.TestCase):
    def test_arithmetic_mean_ignores_alpha_without_overflow(self):
        rgba = np.array([[[255, 255, 255, 0], [255, 0, 0, 255]]], np.uint8)
        np.testing.assert_array_equal(rgb2grayscale(rgba), [[255, 85]])
        np.testing.assert_allclose(rgb2grayscale(rgba / 255), [[1, 1 / 3]])
        np.testing.assert_array_equal(rgb2grayscale(rgba[..., 0]), [[255, 255]])

    def test_all_intensities_at_every_threshold_including_odd_shapes(self):
        # The scalar reference uses the original pixel, never the binary result.
        gray = np.repeat(np.arange(256, dtype=np.uint8), 4).reshape(256, 4)
        gray = np.repeat(gray, 4, axis=0)
        for levels, matrix in ((2, BINARY), (4, FOUR_LEVEL)):
            step = 255 // (levels - 1)
            actual = ordered_dither(gray, levels)
            for (i, j), value in np.ndenumerate(gray):
                q, r = divmod(int(value), step)
                threshold = int(matrix[i % len(matrix), j % len(matrix)])
                self.assertEqual(actual[i, j], step * (q + (r > threshold)))
            np.testing.assert_array_equal(ordered_dither(gray[:17, :3], levels), actual[:17, :3])
        self.assertEqual(ascii_art(np.array([[0, 255]], np.uint8), 2), ". \n")

    def test_equalization_matches_luminance_reference_and_leaves_input_untouched(self):
        src = np.array([[[0, 0, 0], [4, 8, 12]], [[30, 60, 90], [255, 0, 0]]], np.uint8)
        copy = src.copy()
        gray = cv2.cvtColor(src, cv2.COLOR_BGR2GRAY)
        target = cv2.equalizeHist(gray)
        self.assertFalse(is_grayscale(src))
        self.assertTrue(is_grayscale(cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR)))
        np.testing.assert_array_equal(equalize(gray), target)
        result = equalize(src)
        for (i, j), value in np.ndenumerate(gray):
            expected = np.rint(src[i, j].astype(float) * int(target[i, j]) / max(int(value), 1))
            np.testing.assert_array_equal(result[i, j], np.clip(expected, 0, 255))
        np.testing.assert_array_equal(src, copy)
        self.assertEqual(histogram(result).sum(), 4)

    def test_unsharp_both_filters_preserve_constants_and_saturate(self):
        flat = np.full((9, 7, 3), 123, np.uint8)
        for mode in ("average", "median"):
            np.testing.assert_array_equal(unsharp_masking(flat, mode, 5, 3), flat)
            impulse = flat.copy()
            impulse[4, 4] = 240
            impulse[1, 1] = 4
            out = unsharp_masking(impulse, mode, 3, 2)
            self.assertTrue(np.all(out[4, 4] == 255))
            self.assertTrue(np.all(out[1, 1] == 0))
            np.testing.assert_array_equal(unsharp_masking(impulse, mode, 3, 0), impulse)
        with self.assertRaises(ValueError):
            unsharp_masking(flat, "median", 4, 1)

    def test_non_square_quarter_turns_and_odd_even_centers(self):
        for shape in ((3, 6), (4, 5), (5, 7), (1, 1), (129, 9)):
            image = np.arange(np.prod(shape)).reshape(shape).astype(np.uint8)
            for angle in (0, 90, 180, -90, 360):
                size, center, offset = rotation_geometry(shape, angle, True)
                for method in ("neighbor", "bilinear"):
                    out = rotate(image, size, angle, center, method, offset=offset)
                    np.testing.assert_array_equal(out, np.rot90(image, angle // 90))

    def test_bilinear_blends_zero_border_instead_of_dropping_pixels(self):
        single = np.array([[200]], np.uint8)
        shifted = rotate(single, (1, 2), 0, (0, 0), "bilinear", offset=(0.25, 0))
        np.testing.assert_array_equal(shifted, [[150, 50]])
        with self.assertRaises(ValueError):
            rotate(single, (1, 1), 0, (0, 0), "unknown")

    def test_manual_rotation_is_close_to_independent_opencv_sampler(self):
        image = np.random.default_rng(4).integers(0, 256, (59, 102), dtype=np.uint8)
        for angle in (13, -37):
            size, center, offset = rotation_geometry(image.shape, angle, True)
            matrix = cv2.getRotationMatrix2D(center, angle, 1)
            matrix[:, 2] += offset
            for method, flag in (("neighbor", cv2.INTER_NEAREST), ("bilinear", cv2.INTER_LINEAR)):
                expected = cv2.warpAffine(image, matrix, size[::-1], flags=flag)
                actual = rotate(image, size, angle, center, method, offset=offset)
                # OpenCV uses discretized interpolation tables and rounding.
                self.assertLess(cv2.absdiff(actual, expected).mean(), 1.5)

    def test_noise_is_independent_per_pixel_seeded_and_handles_odd_width(self):
        source = np.arange(15, dtype=np.uint8).reshape(3, 5)
        np.testing.assert_array_equal(zero_mean_gaussian_noise(source, 0), source)
        flat = np.full((401, 403), 128, np.uint8)
        out = zero_mean_gaussian_noise(flat, 12, seed=7)
        np.testing.assert_array_equal(out, zero_mean_gaussian_noise(flat, 12, seed=7))
        self.assertFalse(np.array_equal(out, zero_mean_gaussian_noise(flat, 12, seed=8)))
        self.assertAlmostEqual(float(out.mean()), 128, delta=0.15)
        self.assertAlmostEqual(float(out.std()), 12, delta=0.15)
        with self.assertRaises(ValueError):
            zero_mean_gaussian_noise(source, -1)

    def test_descriptive_modules_and_denoise(self):
        from imageops.denoise import denoise
        from imageops.rotate import rotate as named_rotate
        self.assertIs(named_rotate, rotate)
        image = np.zeros((11, 13), np.uint8)
        image[5, 6] = 255
        self.assertFalse(denoise(image).any())
        self.assertEqual(int(denoise(image, "average")[5, 6]), 28)
        np.testing.assert_array_equal(denoise(image, "median", 5), cv2.medianBlur(image, 5))
        with self.assertRaises(ValueError):
            denoise(image, "median", 4)
