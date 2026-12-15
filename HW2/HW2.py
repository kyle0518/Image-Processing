"""Compatibility entry point. New code can import imageops.dither."""

if __name__ == "__main__":
    from pathlib import Path
    import sys

    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from imageops.dither import BINARY, FOUR_LEVEL, ascii_art, ordered_dither, process

if __name__ == "__main__":
    from image_lab import main

    main("hw2", sys.modules[__name__])
