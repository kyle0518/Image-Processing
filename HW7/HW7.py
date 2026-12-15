"""HW7: reproducible, vectorized Box–Muller noise and clipped intensity histograms."""

import cv2
import numpy as np


def zero_mean_gaussian_noise(img, sigma, *, seed=None):
    """Add independent N(0, sigma²) samples, then round and saturate to uint8."""
    if not np.isfinite(sigma) or not 0 <= sigma <= 10000:
        raise ValueError("sigma must be between 0 and 10000")
    rng = np.random.default_rng(seed)
    # 1-u is in (0, 1]; unlike log(u), this cannot take log(0).
    u, v = rng.random((2, (img.size + 1) // 2))
    radius = sigma * np.sqrt(-2 * np.log1p(-u))
    phase = 2 * np.pi * v
    samples = np.column_stack((radius * np.cos(phase), radius * np.sin(phase)))
    # Odd pixel counts need only the first sample of the last pair.
    noisy = img + samples.ravel()[:img.size].reshape(img.shape)
    return np.clip(np.rint(noisy), 0, 255).astype(np.uint8)


def draw_histogram(img, title):
    import matplotlib.pyplot as plt

    plt.title(title)
    plt.xlim(0, 255)
    plt.bar(np.arange(256), np.bincount(img.ravel(), minlength=256), width=1)
    plt.show()


def process(image, options):
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    noisy = zero_mean_gaussian_noise(gray, options.sigma, seed=options.seed)
    return {"original": gray, "noisy": noisy}


if __name__ == "__main__":
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from image_lab import main

    main("hw7", sys.modules[__name__])
