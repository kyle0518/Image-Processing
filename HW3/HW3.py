"""Compatibility entry point. New code can import imageops.equalize."""

if __name__ == "__main__":
    from pathlib import Path
    import sys

    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from imageops.equalize import equalize, is_grayscale, process

if __name__ == "__main__":
    from image_lab import main

    main("hw3", sys.modules[__name__])
