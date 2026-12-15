"""HW3: histogram equalization by grayscale intensity or luminance ratio."""

import cv2
import numpy as np


def is_grayscale(img):
    if img.ndim == 2:
        return True
    return (img.ndim == 3 and img.shape[2] >= 3
            and np.array_equal(img[..., 0], img[..., 1])
            and np.array_equal(img[..., 0], img[..., 2]))


def equalize(image):
    if image.ndim == 2:
        return cv2.equalizeHist(image)
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    target = cv2.equalizeHist(gray)
    if is_grayscale(image):
        return target
    # Scaling all three channels by the same factor preserves their ratio
    # until clipping. A zero-luminance pixel cannot be scaled by division.
    ratio = np.divide(target, gray, out=np.zeros_like(gray, dtype=np.float64), where=gray != 0)
    return np.rint(np.clip(image * ratio[..., None], 0, 255)).astype(np.uint8)


def process(image, options):
    source = image[..., 0] if is_grayscale(image) else image
    return {"original": source, "equalized": equalize(source)}


if __name__ == "__main__":
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from image_lab import main

    main("hw3", sys.modules[__name__])
