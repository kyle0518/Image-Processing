# Image Processing Lab

Six small experiments in NumPy and OpenCV, from arithmetic grayscale to manual bilinear rotation. Compare the algorithms on one image, save lossless PNGs and numerical reports, or inspect the intermediate results in a Matplotlib window.

The original coursework folders and Python entry points are preserved. The numbering jumps from HW5 to HW7 because this repository has no HW6 exercise.

## First run

Use Python 3.10+ in a virtual environment. The headless path needs neither a desktop nor a GPU. These commands run from the repository root; the examples were checked with Python 3.12.

```sh
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
source .venv/bin/activate
python -m pip install -r requirements.txt
python image_lab.py all HW5/duck.png -o results --angle 30 --expand --sigma 12 --seed 7
```

Open `results/hw5/bilinear.png` beside `results/hw5/opencv_bilinear.png`. Both should show the same orientation with the entire image in frame. The supplied 953 × 960 input becomes **1306 × 1308 pixels** (height × width) with these settings. Read `results/hw5/report.json` for the mean absolute pixel difference. It need not be zero: the manual sampler uses floating-point weights, while OpenCV quantizes interpolation coefficients.

Each lesson writes to a separate folder under the output path. Rerunning into a nonempty lesson folder stops with an error; choose a different directory or pass `--overwrite` to replace named outputs. Unrelated files and older optional outputs are not cleaned up. Keep source images outside the output folders.

## Experiments

Use an 8-bit grayscale, RGB or RGBA image. The loader drops alpha rather than compositing it. All examples below work independently of the first run and use their own subfolder in `examples/`.

| Lesson | Command | What to inspect |
| --- | --- | --- |
| [HW1](HW1/HW1.py) | `python image_lab.py hw1 HW5/duck.png -o examples` | `grayscale.png` uses (R + G + B) / 3, not luminance weighting. |
| [HW2](HW2/HW2.py) | `python image_lab.py hw2 HW2/test.png --ascii-width 80 -o examples` | Compare `binary.png` and `four_level.png`; `preview.txt` is an ASCII rendering of the binary result. |
| [HW3](HW3/HW3.py) | `python image_lab.py hw3 HW3/test.jpg -o examples` | `equalized.png` scales color channels by the equalized luminance ratio. Bright channels may clip. |
| [HW4](HW4/HW4.py) | `python image_lab.py hw4 HW4/test.png --filter average --amount 2 --compare -o examples` | Compare `average.png`, `median.png`, `unsharp.png` and the four extra gains. |
| [HW5](HW5/HW5.py) | `python image_lab.py hw5 --angle 90 --expand -o examples` | `neighbor.png` and `bilinear.png` use inverse mapping. The two `opencv_*.png` files are independent references. |
| [HW7](HW7/HW7.py) | `python image_lab.py hw7 --sigma 12 --seed 7 -o examples` | `noisy.png` adds independent Box–Muller samples, then rounds and clips to [0, 255]. |

HW3 and HW7 also write `histogram.csv` with one row for each intensity 0–255. Each count column sums to the pixel count. For color images the histogram uses luminance, not the pooled RGB channels. Every `report.json` records output shapes and run options; HW7 reports the **observed** mean and standard deviation after clipping, which can differ from the requested Gaussian parameters.

### Options

```text
python image_lab.py {all,hw1,hw2,hw3,hw4,hw5,hw7} [IMAGE] [OPTIONS]
```

| Option | Applies to | Default and behavior |
| --- | --- | --- |
| `IMAGE` | All | Required except HW5 (bundled duck resized to 500 × 500) and HW7 (300 × 300 gray field, intensity 100). Explicit input keeps its source dimensions. |
| `-o DIR`, `--output DIR` | All | Save PNGs and reports without opening windows. Without it, preview interactively. |
| `--show` | All | Also preview saved results. A graphical Matplotlib backend is required to see windows. |
| `--overwrite` | All | Allow replacement of named outputs in an existing folder. |
| `--ascii-width N` | HW2 | Optional, 1–512 columns. Requires `-o`. |
| `--kernel-size N` | HW4 | 7; odd integer from 3 to 63. |
| `--filter {average,median}` | HW4 | `median`. Selects the smoothing step for unsharp masking. |
| `--amount K` | HW4 | 0.8; gain from 0 to 100 in `original + K × (original − blurred)`. |
| `--compare` | HW4 | Also write average-filter variants with gains 0.2, 1, 2 and 3. |
| `--angle DEG` | HW5 | 30; positive angles rotate counterclockwise around the pixel-grid center. |
| `--expand` | HW5 | Fit the rotated rectangle. Otherwise the canvas stays fixed. Outside pixels are black. |
| `--sigma S` | HW7 | 200; standard deviation from 0 to 10,000 in intensity units. Try 12 for subtle grain. |
| `--seed N` | HW7 | 0; non-negative seed for reproducible noise. |

`all` accepts every lesson-specific option. For help on one command, run `python image_lab.py hw5 --help`. Direct entry points accept the same options, e.g. `python HW5/HW5.py HW5/duck.png --angle -15 -o direct`. With no arguments, HW1–4 prompt for a filename as before. Importing a function does not read a file or launch a GUI.

## Static comparison gallery

```sh
python build_gallery.py
python -m http.server 8000 --bind 127.0.0.1 --directory dist
```

Open [the local gallery](http://127.0.0.1:8000/), choose an experiment and drag the divider or focus it and use the arrow keys. Download the synthetic chart and run the displayed command to reproduce a result locally. The build uses only a procedural color chart and these algorithms, not the coursework photos or local experiment folders. It requires an empty output directory; a different path can be passed to `build_gallery.py`.

For GitHub Pages, select **Settings → Pages → Source: GitHub Actions**, then run **Verify and publish Pages** manually on `main`. The [workflow](.github/workflows/pages.yml) tests the code and the gallery before uploading only `dist/`. A push does not trigger this workflow. All site paths are relative. There is no upload service or Python runtime on the site.

## Verification and contributions

```sh
python -m unittest discover -s tests -v
# Optional browser checks, after building dist/:
python -m pip install playwright
python -m playwright install chromium
python tests/browser_smoke.py
```

The numerical suite checks every 8-bit value against the original dithering thresholds, rotations of rectangular images, interpolation at boundaries, seeded noise statistics and agreement between the six scripts and the shared CLI. Browser checks cover desktop and mobile sizes, the comparison slider and downloads. Set `CHROMIUM_PATH` to use an existing browser executable.

For changes, include a tiny numerical example and a regression test. Keep GUI calls out of imports. The historical PyInstaller artifacts and specs are not used by this workflow; run the source rather than relying on old binaries. No project-wide license is present in the repository.
