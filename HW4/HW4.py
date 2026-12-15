"""HW4: compare two smoothers and sharpen with a scaled high-pass residual."""

import cv2
import numpy as np


def _validate(mode, size, amount):
    if mode not in ("average", "median"):
        raise ValueError("filter must be average or median")
    if size < 3 or size % 2 == 0 or size > 63:
        raise ValueError("kernel size must be odd, between 3 and 63")
    if not np.isfinite(amount) or not 0 <= amount <= 100:
        raise ValueError("amount must be between 0 and 100")


def _blur(image, mode, size):
    if mode == "median":
        return cv2.medianBlur(image, size)
    # Do not round the mean before computing the high-pass residual.
    return cv2.boxFilter(image, cv2.CV_32F, (size, size))


def _sharpen(original, blurred, amount):
    return cv2.addWeighted(original, 1 + amount, blurred, -amount, 0, dtype=cv2.CV_8U)


def unsharp_masking(original, mode, u_kernel_size, u_k, verbose=False):
    _validate(mode, u_kernel_size, u_k)
    blurred = _blur(original, mode, u_kernel_size)
    if verbose:
        print(f"{mode}, kernel={u_kernel_size}, gain={u_k}")
    return _sharpen(original, blurred, u_k)


def process(image, options):
    size = options.kernel_size
    _validate(options.filter, size, options.amount)
    average = _blur(image, "average", size)
    median = _blur(image, "median", size)
    selected = average if options.filter == "average" else median
    result = {
        "original": image,
        "average": np.rint(average).astype(np.uint8),
        "median": median,
        "unsharp": _sharpen(image, selected, options.amount),
    }
    if options.compare:
        for k in (0.2, 1, 2, 3):
            result[f"average_k{k}"] = _sharpen(image, average, k)
    return result


if __name__ == "__main__":
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from image_lab import main

    main("hw4", sys.modules[__name__])
