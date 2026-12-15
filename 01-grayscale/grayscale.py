"""Run the grayscale operation without a subcommand. See imageops.grayscale for the API."""

if __name__ == "__main__":
    from pathlib import Path
    import sys

    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from image_lab import main
    from imageops import grayscale

    main("grayscale", grayscale)
