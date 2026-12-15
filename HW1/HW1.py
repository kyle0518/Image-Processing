"""Compatibility entry point. New code can import imageops.grayscale."""

if __name__ == "__main__":
    from pathlib import Path
    import sys

    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from imageops.grayscale import rgb2grayscale, process

if __name__ == "__main__":
    from image_lab import main

    main("hw1", sys.modules[__name__])
