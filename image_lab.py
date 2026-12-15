"""Run one exercise or compare all six, without requiring a GUI."""

import argparse
import csv
import importlib
import json
from pathlib import Path
import sys

import cv2
import numpy as np


ROOT = Path(__file__).resolve().parent
LESSONS = {
    "hw1": "Arithmetic grayscale",
    "hw2": "Ordered dithering",
    "hw3": "Histogram equalization",
    "hw4": "Smoothing and unsharp masking",
    "hw5": "Inverse rotation and interpolation",
    "hw7": "Box–Muller Gaussian noise",
}


def add_options(parser, lesson):
    parser.set_defaults(lesson=lesson)
    parser.add_argument("image", nargs="?", type=Path, help="input image")
    parser.add_argument("-o", "--output", type=Path, help="write OUTPUT/<lesson>/ instead of opening windows")
    parser.add_argument("--show", action="store_true", help="also open the interactive comparison")
    parser.add_argument("--overwrite", action="store_true", help="replace named outputs in a nonempty folder")
    if lesson in ("hw2", "all"):
        parser.add_argument("--ascii-width", type=int, help="write an ASCII preview, 1–512 columns")
    if lesson in ("hw4", "all"):
        parser.add_argument("--kernel-size", type=int, default=7, help="odd, 3–63 (default: 7)")
        parser.add_argument("--filter", choices=("average", "median"), default="median")
        parser.add_argument("--amount", type=float, default=0.8, help="sharpening gain, 0–100 (default: 0.8)")
        parser.add_argument("--compare", action="store_true", help="compare four additional average-filter gains")
    if lesson in ("hw5", "all"):
        parser.add_argument("--angle", type=float, default=30, help="counterclockwise degrees (default: 30)")
        parser.add_argument("--expand", action="store_true", help="grow the canvas to fit the rotated input")
    if lesson in ("hw7", "all"):
        parser.add_argument("--sigma", type=float, default=200, help="noise standard deviation (default: 200)")
        parser.add_argument("--seed", type=int, default=0, help="non-negative noise seed (default: 0)")


def read_image(path):
    """Decode once, discard optional alpha, and reject unsupported intensity ranges."""
    data = np.fromfile(path, dtype=np.uint8)
    image = cv2.imdecode(data, cv2.IMREAD_UNCHANGED) if data.size else None
    if image is None:
        raise ValueError(f"cannot decode image: {path}")
    if image.dtype != np.uint8:
        raise ValueError("expected an 8-bit image; convert high-bit-depth inputs first")
    if image.ndim == 2:
        return cv2.cvtColor(image, cv2.COLOR_GRAY2BGR)
    if image.shape[2] not in (3, 4):
        raise ValueError("expected grayscale, RGB or RGBA pixels")
    return np.ascontiguousarray(image[..., :3])


def load_input(args):
    if args.image is not None:
        return read_image(args.image)
    if args.lesson == "hw5":
        return cv2.resize(read_image(ROOT / "HW5" / "duck.png"), (500, 500))
    if args.lesson == "hw7":
        return np.full((300, 300, 3), 100, np.uint8)
    raise ValueError("provide the input image path")


def histogram(image):
    gray = image if image.ndim == 2 else cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    return np.bincount(gray.ravel(), minlength=256)


def preview(name, images, histograms):
    import matplotlib.pyplot as plt

    columns = min(3, len(images))
    rows = (len(images) + columns - 1) // columns + bool(histograms)
    fig, axes = plt.subplots(rows, columns, squeeze=False, figsize=(4 * columns, 3 * rows))
    fig.suptitle(LESSONS[name])
    for axis in axes.flat:
        axis.set_visible(False)
    for axis, (label, image) in zip(axes.flat, images.items()):
        axis.set_visible(True)
        axis.set_title(label)
        axis.imshow(image[..., ::-1] if image.ndim == 3 else image, cmap="gray", vmin=0, vmax=255)
        axis.axis("off")
    for axis, counts in zip(axes[-1], histograms.values()):
        axis.set_visible(True)
        axis.bar(np.arange(256), counts, width=1)
        axis.set_xlim(0, 255)
        axis.set_xlabel("Intensity")
        axis.set_ylabel("Pixels")
    fig.tight_layout()
    plt.show()
    plt.close(fig)


def summarize(name, images):
    result = {"images": {label: list(image.shape) for label, image in images.items()}}
    if name == "hw5":
        result["mae_vs_opencv"] = {
            key: float(cv2.absdiff(images[key], images["opencv_" + key]).mean())
            for key in ("neighbor", "bilinear")
        }
    if name == "hw7":
        delta = images["noisy"].astype(float) - images["original"]
        result["observed_noise"] = {"mean": float(delta.mean()), "std": float(delta.std())}
    return result


def save(folder, images, histograms, report, ascii_text):
    folder.mkdir(exist_ok=True, parents=True)
    for label, image in images.items():
        success, data = cv2.imencode(".png", image)
        if not success:
            raise ValueError(f"cannot encode {label}")
        (folder / f"{label}.png").write_bytes(data.tobytes())
    if histograms:
        with (folder / "histogram.csv").open("w", newline="", encoding="utf-8") as file:
            writer = csv.writer(file)
            writer.writerow(["intensity", *histograms])
            writer.writerows(zip(range(256), *histograms.values()))
    if ascii_text is not None:
        (folder / "preview.txt").write_text(ascii_text, encoding="utf-8")
    (folder / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


def validate(args, names):
    width = getattr(args, "ascii_width", None)
    if width is not None and (not 1 <= width <= 512 or args.output is None):
        raise ValueError("--ascii-width requires --output and a width from 1 to 512")
    if "hw4" in names:
        if not 3 <= args.kernel_size <= 63 or args.kernel_size % 2 == 0:
            raise ValueError("kernel size must be odd, between 3 and 63")
        if not 0 <= args.amount <= 100:
            raise ValueError("amount must be between 0 and 100")
    if "hw5" in names and not np.isfinite(args.angle):
        raise ValueError("angle must be finite")
    if "hw7" in names and (args.seed < 0 or not 0 <= args.sigma <= 10000):
        raise ValueError("seed must be non-negative; sigma must be between 0 and 10000")
    if args.output is None:
        return
    for name in names:
        folder = args.output / name
        if not folder.exists():
            continue
        if not folder.is_dir() or folder.is_symlink():
            raise ValueError(f"expected a regular directory: {folder}")
        for path in folder.iterdir():
            if not args.overwrite:
                raise ValueError(f"{folder} is not empty; change --output or pass --overwrite")
            if path.is_symlink() or (args.image and path.samefile(args.image)):
                raise ValueError(f"refusing to overwrite an input or symlink: {path}")


def main(lesson=None, local_module=None):
    parser = argparse.ArgumentParser(description=__doc__)
    if lesson:
        add_options(parser, lesson)
    else:
        commands = parser.add_subparsers(required=True)
        for name, title in {"all": "Run all exercises", **LESSONS}.items():
            add_options(commands.add_parser(name, help=title, description=title), name)
    args = parser.parse_args()
    if lesson in ("hw1", "hw2", "hw3", "hw4") and len(sys.argv) == 1:
        try:
            args.image = Path(input("Please enter the name of an image file : ").strip())
        except EOFError:
            parser.error("provide the input image path")
    names = tuple(LESSONS) if args.lesson == "all" else (args.lesson,)
    try:
        validate(args, names)
        image = load_input(args)
        for name in names:
            module = local_module or importlib.import_module(f"{name.upper()}.{name.upper()}")
            images = module.process(image, args)
            histograms = {}
            if name in ("hw3", "hw7"):
                histograms = {key: histogram(img) for key, img in images.items()}
            text = None
            if name == "hw2" and args.ascii_width:
                text = module.ascii_art(images["binary"], args.ascii_width)
            if args.output is not None:
                folder = args.output / name
                report = summarize(name, images)
                report["options"] = {key: val for key, val in vars(args).items()
                                     if key not in {"image", "output", "show", "overwrite", "lesson"}}
                save(folder, images, histograms, report, text)
                print(f"{name}: {folder} ({len(images)} PNGs)")
            if args.show or args.output is None:
                preview(name, images, histograms)
    except (ValueError, OSError, cv2.error) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
