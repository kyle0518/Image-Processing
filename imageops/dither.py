"""Ordered dithering with the original 4×4 and 2×2 threshold maps."""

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


DEFAULT_RAMP = " .:-=+*#%@"


def _cell_ink(ink, columns, rows):
    """Integrate a pixel grid over a text grid without rounding partial pixels."""
    height, width = ink.shape
    # In scaled coordinates one source pixel spans columns × rows units and
    # one output cell spans width × height units. Sum vertical strips, then
    # evaluate horizontal prefix sums at the exact boundaries of each cell.
    edges, fraction = np.divmod(np.arange(columns + 1, dtype=np.int64) * width, columns)
    start = np.minimum(edges, width - 1)
    sums = np.empty((rows, columns), np.int64)
    prefix = np.empty(width + 1, np.int64)
    prefix[0] = 0
    for y in range(rows):
        top, bottom = y * height, (y + 1) * height
        first, end = top // rows, (bottom + rows - 1) // rows
        weights = np.full(end - first, rows, np.int64)
        weights[0] -= top - first * rows
        weights[-1] -= end * rows - bottom
        strip = weights @ ink[first:end]
        np.cumsum(strip, out=prefix[1:])
        sums[y] = np.diff(prefix[edges] * columns + strip[start] * fraction)
    return sums


def render_ascii(image, columns=80, rows=None, *, ramp=DEFAULT_RAMP, invert=False,
                 bayer=False, background="white"):
    """Render an 8-bit grayscale/BGR/BGRA array as an exact text rectangle."""
    if image.dtype != np.uint8 or not image.size or image.ndim not in (2, 3):
        raise ValueError("expected a nonempty 8-bit grayscale, BGR or BGRA image")
    if not isinstance(columns, int) or not 1 <= columns <= 512:
        raise ValueError("columns must be a whole number from 1 to 512")
    if not isinstance(ramp, str) or not 2 <= len(ramp) <= 32 or len(set(ramp)) < 2 or not all(
            32 <= ord(char) <= 126 for char in ramp):
        raise ValueError("use 2–32 printable ASCII characters with at least two different symbols")
    if background not in ("white", "black"):
        raise ValueError("background must be white or black")
    h, w = image.shape[:2]
    if rows is None:
        # Monospace cells in the editor are about twice as tall as wide.
        rows = max(1, (h * columns + w) // (2 * w))
        if rows > 512:
            raise ValueError("auto rows exceeds 512; reduce --ascii-width or set --ascii-height")
    if not isinstance(rows, int) or not 1 <= rows <= 512:
        raise ValueError("rows must be a whole number from 1 to 512")

    if image.ndim == 2:
        gray = image.astype(np.uint32)
        alpha = 255
    elif image.shape[2] in (3, 4):
        blue, green, red = (image[..., i].astype(np.uint32) for i in range(3))
        gray = (114 * blue + 587 * green + 299 * red + 500) // 1000
        alpha = image[..., 3] if image.shape[2] == 4 else 255
    else:
        raise ValueError("expected three BGR or four BGRA channels")
    ink = (255 - gray if background == "white" else gray) * alpha
    summed = _cell_ink(ink, columns, rows)
    full = 255 * 255 * w * h
    scaled = (full - summed if invert else summed) * (len(ramp) - 1)
    level, remainder = np.divmod(scaled, full)
    if bayer:
        thresholds = BINARY[np.arange(rows)[:, None] % 4, np.arange(columns) % 4].astype(np.int64) + 8
    else:
        thresholds = 128
    level += remainder * 256 >= thresholds * full
    glyphs = np.frombuffer(ramp.encode("ascii"), dtype=np.uint8)[level]
    # Keep the final column, even if it is a space. No extra blank last row.
    return "\n".join(row.tobytes().decode("ascii") for row in glyphs)


def process(image, options):
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    return {"grayscale": gray, "binary": ordered_dither(gray, 2),
            "four_level": ordered_dither(gray, 4)}
