"""Build a static lesson gallery with a synthetic chart, never a user's image."""

import argparse
from pathlib import Path
from shutil import copyfile

import cv2
import numpy as np

from HW1.HW1 import process as grayscale
from HW2.HW2 import process as dither
from HW3.HW3 import process as equalize
from HW4.HW4 import process as sharpen
from HW5.HW5 import process as rotate
from HW7.HW7 import process as noise


def chart():
    """A color ramp, sharp boundaries, thin lines and a variable-frequency sweep."""
    y, x = np.indices((432, 720))
    ramp = x / 719
    level = 0.5 + 0.5 * np.cos(2 * np.pi * (ramp[..., None] + [0, .34, .67]))
    image = np.rint(60 + 148 * level * (.55 + y[..., None] / 864)).astype(np.uint8)
    radius = np.hypot(x - 205, y - 210)
    disk = radius < 144
    rings = ((radius // 16) % 2 == 0) & disk
    image[disk] = (28, 169, 245)
    image[rings] = (36, 116, 229)
    image[radius < 68] = (231, 244, 252)
    tile = (x >= 398) & (x < 646) & (y >= 85) & (y < 324)
    sweep = np.rint(128 + 65 * np.cos((x - 398) ** 2 / 160))
    image[tile] = sweep[tile, None].astype(np.uint8)
    image[355:394, 74:646] = np.linspace(45, 205, 572, dtype=np.uint8)[None, :, None]
    return image


def build(destination):
    if destination.exists() and (not destination.is_dir() or any(destination.iterdir())):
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
    for name in ("index.html", "style.css", "gallery.js"):
        copyfile(Path(__file__).resolve().parent / "gallery" / name, destination / name)
    print(f"{destination}: {len(images)} generated PNGs and 3 static files")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", nargs="?", type=Path, default=Path("dist"))
    try:
        build(parser.parse_args().destination)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
