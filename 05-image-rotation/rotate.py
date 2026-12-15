"""Run the rotate operation without a subcommand. See imageops.rotate for the API."""

if __name__ == "__main__":
    from pathlib import Path
    import sys

    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from image_lab import main
    from imageops import rotate

    main("rotate", rotate)
