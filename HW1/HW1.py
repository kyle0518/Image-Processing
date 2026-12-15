"""HW1: arithmetic RGB mean, not perceptual luminance."""

import numpy as np


def rgb2grayscale(image):
    """Return the channel mean in the input range, ignoring optional alpha."""
    if image.ndim == 2:
        return image.copy()
    if image.ndim != 3 or image.shape[2] not in (3, 4):
        raise ValueError("expected grayscale, RGB or RGBA pixels")
    return np.mean(image[..., :3], axis=2)


def process(image, options):
    gray = np.rint(rgb2grayscale(image)).astype(np.uint8)
    return {"original": image, "grayscale": gray}


if __name__ == "__main__":
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from image_lab import main

    main("hw1", sys.modules[__name__])
