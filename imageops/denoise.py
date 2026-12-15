"""Smooth an image directly, without running the full sharpening comparison."""

import numpy as np

from .sharpen import smooth


def denoise(image, mode="median", size=3):
    """Return an 8-bit image using a box mean or per-channel median."""
    if image.dtype != np.uint8 or image.ndim not in (2, 3) or not image.size:
        raise ValueError("expected a nonempty 8-bit grayscale or color image")
    result = smooth(image, mode, size)
    return np.rint(result).astype(np.uint8) if mode == "average" else result


def process(image, options):
    return {"original": image, "denoised": denoise(image, options.filter, options.kernel_size)}
