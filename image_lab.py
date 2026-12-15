"""Apply image filters or compare all seven operations, without requiring a GUI."""

import argparse
import csv
import importlib
import json
from pathlib import Path
import sys

import cv2
import numpy as np


ROOT = Path(__file__).resolve().parent
OPERATIONS = {
    "grayscale": "Arithmetic grayscale",
    "dither": "Ordered dithering",
    "equalize": "Histogram equalization",
    "sharpen": "Smoothing and unsharp masking",
    "denoise": "Mean or median smoothing",
    "rotate": "Inverse rotation and interpolation",
    "noise": "Box–Muller Gaussian noise",
}
LEGACY = {"hw1": "grayscale", "hw2": "dither", "hw3": "equalize",
          "hw4": "sharpen", "hw5": "rotate", "hw7": "noise"}
LESSONS = {name: OPERATIONS[op] for name, op in LEGACY.items()}


def operations(command):
    """(output directory, implementation) pairs, preserving existing paths."""
    if command == "all":
        return list(LEGACY.items())
    if command == "batch":
        return [(name, name) for name in OPERATIONS]
    return [(command, LEGACY.get(command, command))]


def add_options(parser, lesson):
    parser.set_defaults(lesson=lesson)
    names = {name for _, name in operations(lesson)}
    parser.add_argument("--sample", action="store_true", help="use the synthetic test chart instead of IMAGE")
    parser.add_argument("image", nargs="?", type=Path, help="input image")
    parser.add_argument("-o", "--output", type=Path, help="write OUTPUT/<operation>/ instead of opening windows")
    parser.add_argument("--show", action="store_true", help="also open the interactive comparison")
    parser.add_argument("--overwrite", action="store_true", help="replace named outputs in a nonempty folder")
    if "dither" in names:
        parser.add_argument("--ascii-width", "--columns", type=int, help="text width, 1–512 columns (default: 80 in ASCII mode)")
    if names == {"dither"}:
        parser.add_argument("--format", choices=("image", "ascii"), default="image",
                            help="ASCII writes a text grid to stdout or preview.txt")
        parser.add_argument("--ascii-height", "--rows", type=int, help="exact text rows, 1–512 (default: auto)")
        parser.add_argument("--ramp", help="2–32 printable ASCII characters from blank to dense")
        parser.add_argument("--background", choices=("white", "black"), help="paper color (default: white)")
        parser.add_argument("--invert", action="store_true", help="reverse the text density scale")
        parser.add_argument("--bayer", action="store_true", help="dither character choices with a 4×4 threshold map")
    if {"sharpen", "denoise"} & names:
        parser.add_argument("--kernel-size", type=int, default=7, help="odd, 3–63 (default: 7)")
        parser.add_argument("--filter", choices=("average", "median"), default="median")
    if "sharpen" in names:
        parser.add_argument("--amount", type=float, default=0.8, help="sharpening gain, 0–100 (default: 0.8)")
        parser.add_argument("--compare", action="store_true", help="compare four additional average-filter gains")
    if "rotate" in names:
        parser.add_argument("--angle", type=float, default=30, help="counterclockwise degrees (default: 30)")
        parser.add_argument("--expand", action="store_true", help="grow the canvas to fit the rotated input")
    if "noise" in names:
        parser.add_argument("--sigma", type=float, default=200, help="noise standard deviation (default: 200)")
        parser.add_argument("--seed", type=int, default=0, help="non-negative noise seed (default: 0)")


def read_image(path, *, keep_alpha=False):
    """Decode once. Only text art uses alpha to composite on the selected paper."""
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
    return np.ascontiguousarray(image if keep_alpha else image[..., :3])


def load_input(args, *, direct=False):
    if args.sample:
        if args.image is not None:
            raise ValueError("choose IMAGE or --sample, not both")
        from imageops.sample import chart
        return chart()
    if args.image is not None:
        return read_image(args.image, keep_alpha=getattr(args, "format", None) == "ascii")
    if args.lesson == "hw5" or (direct and args.lesson == "rotate"):
        sample = ROOT / "05-image-rotation" / "examples" / "duck.png"
        return cv2.resize(read_image(sample), (500, 500))
    if args.lesson in ("hw7", "noise"):
        return np.full((300, 300, 3), 100, np.uint8)
    raise ValueError("provide an image path or use --sample")


def histogram(image):
    gray = image if image.ndim == 2 else cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    return np.bincount(gray.ravel(), minlength=256)


def preview(name, images, histograms):
    import matplotlib.pyplot as plt

    columns = min(3, len(images))
    rows = (len(images) + columns - 1) // columns + bool(histograms)
    fig, axes = plt.subplots(rows, columns, squeeze=False, figsize=(4 * columns, 3 * rows))
    fig.suptitle(OPERATIONS[name])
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
    if name == "rotate":
        result["mae_vs_opencv"] = {
            key: float(cv2.absdiff(images[key], images["opencv_" + key]).mean())
            for key in ("neighbor", "bilinear")
        }
    if name == "noise":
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


def validate(args, jobs):
    names = {name for _, name in jobs}
    width = getattr(args, "ascii_width", None)
    if width is not None and not 1 <= width <= 512:
        raise ValueError("--ascii-width must be from 1 to 512")
    if getattr(args, "format", None) == "ascii":
        if args.show:
            raise ValueError("text art uses stdout or --output, not --show")
    else:
        if width is not None and args.output is None:
            raise ValueError("--ascii-width requires --output or --format ascii")
        if names == {"dither"} and (args.ascii_height is not None or args.ramp is not None
                                    or args.background or args.bayer or args.invert):
            raise ValueError("text controls require --format ascii")
    if {"denoise", "sharpen"} & names:
        if not 3 <= args.kernel_size <= 63 or args.kernel_size % 2 == 0:
            raise ValueError("kernel size must be odd, between 3 and 63")
        if "sharpen" in names and not 0 <= args.amount <= 100:
            raise ValueError("amount must be between 0 and 100")
    if "rotate" in names and not np.isfinite(args.angle):
        raise ValueError("angle must be finite")
    if "noise" in names and (args.seed < 0 or not 0 <= args.sigma <= 10000):
        raise ValueError("seed must be non-negative; sigma must be between 0 and 10000")
    if args.output is None:
        return
    for directory, _ in jobs:
        folder = args.output / directory
        if folder.is_symlink():
            raise ValueError(f"refusing to write to a symlink: {folder}")
        if not folder.exists():
            continue
        if not folder.is_dir():
            raise ValueError(f"expected a regular directory: {folder}")
        for path in folder.iterdir():
            if not args.overwrite:
                raise ValueError(f"{folder} is not empty; change --output or pass --overwrite")
            if path.is_symlink() or (args.image and path.samefile(args.image)):
                raise ValueError(f"refusing to overwrite an input or symlink: {path}")


def text_output(image, args):
    from imageops.dither import DEFAULT_RAMP, render_ascii

    columns = args.ascii_width or 80
    ramp = DEFAULT_RAMP if args.ramp is None else args.ramp
    background = args.background or "white"
    text = render_ascii(image, columns, args.ascii_height, ramp=ramp, invert=args.invert,
                        bayer=args.bayer, background=background)
    if args.output is None:
        sys.stdout.write(text)
        return
    folder = args.output / args.lesson
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "preview.txt").write_text(text, encoding="ascii", newline="\n")
    report = {"format": "ascii", "columns": columns, "rows": text.count("\n") + 1,
              "ramp": ramp, "background": background, "invert": args.invert, "bayer": args.bayer}
    (folder / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"dither: {folder / 'preview.txt'} ({columns} × {report['rows']} characters)")


def main(lesson=None, local_module=None):
    parser = argparse.ArgumentParser(description=__doc__)
    if lesson:
        add_options(parser, lesson)
    else:
        commands = parser.add_subparsers(required=True, metavar="COMMAND")
        for name, title in {"batch": "Run all seven operations", **OPERATIONS}.items():
            add_options(commands.add_parser(name, help=title, description=title), name)
        for name, title in {"all": "Legacy six-operation batch", **LESSONS}.items():
            add_options(commands.add_parser(name, description=title), name)
        parser.epilog = "The original hw1–hw5, hw7 and all commands still write the legacy folder names."
    args = parser.parse_args()
    if LEGACY.get(lesson, lesson) in ("grayscale", "dither", "equalize", "sharpen", "denoise") and len(sys.argv) == 1:
        try:
            args.image = Path(input("Please enter the name of an image file : ").strip())
        except EOFError:
            parser.error("provide the input image path")
    jobs = operations(args.lesson)
    try:
        validate(args, jobs)
        image = load_input(args, direct=lesson is not None)
        if getattr(args, "format", None) == "ascii":
            text_output(image, args)
            return
        denoised = None
        for directory, name in jobs:
            # The comparison already computed both smoothers. Share the selected
            # pixels in batch mode instead of running a large median filter twice.
            if name == "denoise" and denoised is not None:
                images = {"original": image, "denoised": denoised}
                denoised = None
            else:
                module = local_module or importlib.import_module(f"imageops.{name}")
                images = module.process(image, args)
                if name == "sharpen" and args.lesson == "batch":
                    denoised = images[args.filter]
            histograms = {}
            if name in ("equalize", "noise"):
                histograms = {key: histogram(img) for key, img in images.items()}
            text = None
            if name == "dither" and args.ascii_width:
                text = module.ascii_art(images["binary"], args.ascii_width)
            if args.output is not None:
                folder = args.output / directory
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
