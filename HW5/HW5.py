"""Compatibility entry point. New code can import imageops.rotate."""

if __name__ == "__main__":
    from pathlib import Path
    import sys

    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from imageops.rotate import rotate, rotation_geometry, process

if __name__ == "__main__":
    from image_lab import main

    main("hw5", sys.modules[__name__])
