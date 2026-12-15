"""HW2: ordered dithering with the original 4×4 and 2×2 threshold maps."""

import cv2
import numpy as np


BINARY = np.array([
    [0, 128, 32, 160],
    [192, 64, 224, 96],
    [48, 176, 16, 144],
    [240, 112, 208, 80],
], dtype=np.uint8)
FOUR_LEVEL = np.array([[0, 56], [84, 28]], dtype=np.uint8)


def ordered_dither(gray, levels):
    """Quantize each original pixel, then dither its remainder independently."""
    if gray.ndim != 2 or gray.dtype != np.uint8:
        raise ValueError("expected an 8-bit grayscale image")
    if levels not in (2, 4):
        raise ValueError("levels must be 2 or 4")
    thresholds = BINARY if levels == 2 else FOUR_LEVEL
    step = 255 // (levels - 1)
    # Strided views avoid allocating a full-size repeated threshold image.
    output = np.empty_like(gray)
    rows, cols = thresholds.shape
    for (i, j), threshold in np.ndenumerate(thresholds):
        quotient, remainder = np.divmod(gray[i::rows, j::cols], step)
        output[i::rows, j::cols] = (quotient + (remainder > threshold)) * step
    return output


def ascii_art(binary, width):
    """Convert a binary image to a text preview, allowing for tall glyphs."""
    h, w = binary.shape
    height = max(1, round(h * width / (2 * w)))
    if height * width > 2_000_000:
        raise ValueError("ASCII preview too large; reduce --ascii-width")
    resized = cv2.resize(binary, (width, height), interpolation=cv2.INTER_AREA)
    return "".join("".join(" " if v >= 128 else "." for v in row) + "\n" for row in resized)


def process(image, options):
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    return {"grayscale": gray, "binary": ordered_dither(gray, 2),
            "four_level": ordered_dither(gray, 4)}


if __name__ == "__main__":
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from image_lab import main

    main("hw2", sys.modules[__name__])
