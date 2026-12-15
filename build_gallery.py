"""Build the local editor and Python reference gallery with one approved demo image and a generated test chart."""

import argparse
from pathlib import Path
from shutil import copyfile

import cv2

from imageops.grayscale import process as grayscale
from imageops.dither import process as dither
from imageops.equalize import process as equalize
from imageops.sharpen import process as sharpen
from imageops.rotate import process as rotate
from imageops.noise import process as noise
from imageops.sample import chart


def build(destination):
    if destination.is_symlink() or (destination.exists() and (not destination.is_dir() or any(destination.iterdir()))):
        raise ValueError(f"choose an empty output directory: {destination}")
    destination.mkdir(parents=True, exist_ok=True)
    source = chart()
    options = argparse.Namespace(kernel_size=7, filter="average", amount=2,
                                 compare=False, angle=30, expand=False, seed=7, sigma=24)
    gray = cv2.cvtColor(source, cv2.COLOR_BGR2GRAY)
    d = dither(source, options)
    images = {
        "source": source,
        "gray": gray,
        "mean": grayscale(source, options)["grayscale"],
        "binary": d["binary"],
        "four": d["four_level"],
        "equalized": equalize(source, options)["equalized"],
        "sharpened": sharpen(source, options)["unsharp"],
        "rotated": rotate(source, options)["bilinear"],
        "noisy": noise(source, options)["noisy"],
    }
    for label, image in images.items():
        success, encoded = cv2.imencode(".png", image)
        if not success:
            raise RuntimeError(f"could not encode {label}")
        (destination / f"{label}.png").write_bytes(encoded.tobytes())
    # No globbing: course inputs, archives and local results never go to Pages.
    assets = ("index.html", "style.css", "gallery.js", "filters.js", "editor.js", "editor-sample.png")
    for name in assets:
        src = Path(__file__).resolve().parent / "gallery" / name
        if src.is_symlink() or not src.is_file():
            raise ValueError(f"expected a regular browser asset: {name}")
        copyfile(src, destination / name)
    print(f"{destination}: {len(images)} generated PNGs and {len(assets)} static files")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", nargs="?", type=Path, default=Path("dist"))
    try:
        build(parser.parse_args().destination)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
