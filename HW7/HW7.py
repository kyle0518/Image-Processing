"""Compatibility entry point. New code can import imageops.noise."""

if __name__ == "__main__":
    from pathlib import Path
    import sys

    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from imageops.noise import draw_histogram, zero_mean_gaussian_noise, process

if __name__ == "__main__":
    from image_lab import main

    main("hw7", sys.modules[__name__])
