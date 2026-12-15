"""HW5: inverse rotation with two manual samplers and OpenCV references."""

import cv2
import numpy as np


def _sample(image, x, y):
    """Sample integer coordinates using a zero border, including at corners."""
    h, w = image.shape
    valid = (x >= 0) & (x < w) & (y >= 0) & (y < h)
    values = np.zeros(x.shape, dtype=np.uint8)
    values[valid] = image[y[valid], x[valid]]
    return values


def rotate(image, size, degree, center, interpolation, *, offset=(0, 0)):
    """Rotate grayscale pixels CCW. size=(height, width); center, offset=(x, y)."""
    if image.ndim != 2 or image.dtype != np.uint8:
        raise ValueError("expected an 8-bit grayscale image")
    if interpolation not in ("neighbor", "bilinear"):
        raise ValueError("interpolation must be neighbor or bilinear")
    if not np.isfinite(degree) or min(size) < 1:
        raise ValueError("expected a finite angle and positive dimensions")
    height, width = size
    cx, cy = center
    angle = np.deg2rad(degree % 360)
    cos, sin = np.cos(angle), np.sin(angle)
    result = np.empty(size, np.uint8)
    # Map destination pixel centers back to the source. Stripes bound the
    # temporary coordinate arrays instead of building one tuple per pixel.
    dx = np.arange(width) - offset[0] - cx
    for start in range(0, height, 128):
        stop = min(start + 128, height)
        dy = np.arange(start, stop)[:, None] - offset[1] - cy
        x = cx + cos * dx - sin * dy
        y = cy + sin * dx + cos * dy
        if interpolation == "neighbor":
            result[start:stop] = _sample(image, np.floor(x + .5).astype(int),
                                         np.floor(y + .5).astype(int))
            continue
        left, top = np.floor(x).astype(int), np.floor(y).astype(int)
        a, b = x - left, y - top
        upper = (1 - a) * _sample(image, left, top) + a * _sample(image, left + 1, top)
        lower = (1 - a) * _sample(image, left, top + 1) + a * _sample(image, left + 1, top + 1)
        result[start:stop] = np.rint((1 - b) * upper + b * lower).astype(np.uint8)
    return result


def rotation_geometry(shape, degree, expand):
    if not np.isfinite(degree):
        raise ValueError("angle must be finite")
    height, width = shape
    center = ((width - 1) / 2, (height - 1) / 2)
    if not expand:
        return shape, center, (0, 0)
    theta = np.deg2rad(degree % 360)
    c, s = abs(np.cos(theta)), abs(np.sin(theta))
    # Exclude floating point residue at exact right angles.
    out_h = int(np.ceil(round(height * c + width * s, 10)))
    out_w = int(np.ceil(round(width * c + height * s, 10)))
    offset = ((out_w - width) / 2, (out_h - height) / 2)
    return (out_h, out_w), center, offset


def process(image, options):
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    size, center, offset = rotation_geometry(gray.shape, options.angle, options.expand)
    matrix = cv2.getRotationMatrix2D(center, options.angle % 360, 1)
    matrix[:, 2] += offset
    result = {"original": gray}
    for name, flag in (("neighbor", cv2.INTER_NEAREST), ("bilinear", cv2.INTER_LINEAR)):
        result[name] = rotate(gray, size, options.angle, center, name, offset=offset)
        result["opencv_" + name] = cv2.warpAffine(gray, matrix, size[::-1], flags=flag)
    return result


if __name__ == "__main__":
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from image_lab import main

    main("hw5", sys.modules[__name__])
