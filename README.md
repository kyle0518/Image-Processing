# Image Processing Course Labs

**[Live Demo →](https://kyle0518.github.io/image-processing-course-labs/)** · Try the sample or open a local image.

Turn an image into ASCII art, straighten a scan or remove speckle noise without sending it to a server. The **browser editor** exports full-resolution PNGs or plain text. The **Python toolkit** runs repeatable comparisons and saves the images, histograms and numerical results.

## Try the editor

The editor opens with a user-provided transparent PNG. The separate Python gallery uses a generated chart. No account, installation or personal photo is needed to try it on the web.

1. Choose **Open image**, drop one file onto the page, or keep the sample. Choose **Rotate** → **↶ 90°** with **Expand to fit** checked. The 359 × 720 sample becomes 720 × 359.
2. Switch between **Input**, **Split** and **Result**. Drag the divider, or focus it and use the arrow keys, Home or End.
3. Select **Use result as input** to keep the turn, then try **Dither** → **2 · Black and white**. Without that step, switching tools previews a different operation on the same input.
4. **Download PNG** saves the whole result, never the split view. **Revert to original** discards the chain and restores the file you opened.

| Tool | Browser controls | Useful for |
| --- | --- | --- |
| Dither | 2 or 4 gray levels, or [ASCII art](#make-ascii-art) | Ordered dot patterns for limited palettes, or a grid of characters |
| Rotate | −180° to 180°, nearest or bilinear, optional expansion | Straightening; nearest keeps pixel art crisp |
| Denoise | Median or average, 3 × 3 to 9 × 9 in odd steps | Median removes isolated specks; average softens detail |
| Sharpen | Same filters and windows, gain 0–4 | Restoring local contrast; high gain can add halos |
| Grayscale | Channel average or weighted luminance | Comparing equal weights with a green-sensitive conversion |
| Equalize | Strength 0–100% | Spreading luminance on a low-contrast image; bright colors may clip |
| Noise | Standard deviation 0–80, integer seed 0–4,294,967,295 | Adding repeatable grain for a denoising comparison |

**Files and privacy.** Use a current browser with Web Workers, canvas and `createImageBitmap`. The editor accepts still PNG, JPEG and WebP files up to **20 MiB**, **12,582,912 pixels** and **8,192 px per side**. Expanded rotations must also fit the pixel and side limits. If they don't, turn expansion off or choose a smaller input. The editor doesn't resize silently. A single maximum-sized RGBA buffer takes 48 MiB, and processing needs several buffers; small devices can run out of memory below these limits.

The app reads the file in this tab, not on a backend. It doesn't send the pixels or filename to a server, store edits between visits, or load third-party scripts. Opening the site retrieves its static assets. Once the sample and worker are ready, editing and export work offline in the open tab. Save before reloading. Use [a local build](#run-the-editor-locally) for offline startup.

### Make ASCII art

Select **Dither → ASCII art**. The result is a grid of plain text drawn from local brightness, not OCR. It never changes the input image. Return to **Image** to apply a pixel filter or download a PNG.

- **Columns** and **Rows** each accept 1–512. **Auto rows** assumes cells twice as tall as they are wide: `round(height × columns / (2 × width))`, with at least one row. The 359 × 720 editor sample starts at **64 × 64**. Turn auto off to enter, for example, **96 × 24**. Manual dimensions are exact, even when that stretches the picture.
- **Characters** runs from sparse to dense. The leading space in `" .:-=+*#%@"` matters. Enter 2–32 printable ASCII characters with at least two different symbols. Choose black or white paper to composite transparency, flip density with **Invert**, or enable **Bayer dither** to break up flat bands.
- **Fit** scales the preview without wrapping lines. Turn it off for full-size text and horizontal or vertical scrolling inside the preview. **Copy text** uses the clipboard if allowed. Otherwise use **Select all** and Ctrl+C, ⌘C or the mobile selection menu.
- **Download .txt** keeps every space, including the last column. A 96 × 24 file contains 24 lines of 96 ASCII bytes separated by 23 LF characters, with no extra final newline. View it in a monospace editor with word wrap disabled. Some chat apps trim spaces.

### Browser versus Python

The browser works on 8-bit display colors. Non-geometric operations keep alpha. Rotation interpolates premultiplied colors and leaves uncovered areas transparent. Smoothing replicates edge pixels. The editor uses a worker, sends the source pixels once per input and drops superseded preview requests. Median smoothing slides a two-level histogram across each row rather than sorting a fresh neighborhood at every pixel.

The Python CLI discards alpha for pixel operations but composites it in ASCII mode. It rotates and adds noise in grayscale, uses black outside a rotation and uses OpenCV's default reflected border for box averages. Its random generator, image decoding and rounding also differ. **A matching seed does not mean matching pixels between the two implementations.** Open **Python reference gallery** below the editor for seven precomputed examples, the exact source chart and runnable Python commands. These examples never use your file.

## Python quickstart

Run from the repository root with Python 3.10+ and a virtual environment. The CLI uses NumPy, OpenCV and Matplotlib. No GPU or graphical desktop is needed when saving to a directory. The commands below were checked with Python 3.12.

```sh
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
source .venv/bin/activate
python -m pip install -r requirements.txt
python image_lab.py batch --sample -o results --angle 90 --expand --sigma 12 --seed 7 --ascii-width 80 --kernel-size 3 --filter average --amount 1.2
```

Open `results/rotate/bilinear.png` and `results/rotate/opencv_bilinear.png`. Both are **432 × 720** (width × height). In `results/rotate/report.json`, arrays use **height, width, optional channels**. The sample quarter-turn produced `[720, 432]` and zero mean absolute pixel error against OpenCV for both samplers. At 30°, small differences are normal: the manual sampler uses floating-point weights while OpenCV quantizes interpolation coefficients.

`batch` starts each operation from the **same** input, not from the previous result. To process a real image, replace `--sample` with its path, for example `python image_lab.py denoise "scan.png" --kernel-size 3 -o clean`. To chain steps, pass a saved PNG to the next command and use a separate output directory.

### Run one operation

These examples are independent. Each writes PNGs and `report.json` under `examples/<command>/`. Follow the links for the importable implementations.

| Operation | Command | What to inspect |
| --- | --- | --- |
| [Grayscale](imageops/grayscale.py) | `python image_lab.py grayscale --sample -o examples` | `grayscale.png` is (R + G + B) / 3, not weighted luminance. |
| [Dither](imageops/dither.py) | `python image_lab.py dither --sample --ascii-width 80 -o examples` | `binary.png`, `four_level.png` and `preview.txt` show two threshold maps and a text preview. |
| [Equalize](imageops/equalize.py) | `python image_lab.py equalize --sample -o examples` | `equalized.png` scales color channels by the equalized luminance ratio. |
| [Denoise](imageops/denoise.py) | `python image_lab.py denoise --sample --filter median --kernel-size 3 -o examples` | `denoised.png` contains the selected smoothing result only, alongside the original. |
| [Sharpen](imageops/sharpen.py) | `python image_lab.py sharpen --sample --filter average --amount 2 --compare -o examples` | Compare `average.png`, `median.png`, `unsharp.png` and the extra `average_k*.png` gains. |
| [Rotate](imageops/rotate.py) | `python image_lab.py rotate --sample --angle 30 --expand -o examples` | `neighbor.png` and `bilinear.png` use inverse mapping. The two `opencv_*.png` files are independent references. |
| [Noise](imageops/noise.py) | `python image_lab.py noise --sample --sigma 12 --seed 7 -o examples` | `noisy.png` adds independent Gaussian samples, then rounds and clips to [0, 255]. |

`equalize` and `noise` also write `histogram.csv` with one row per intensity (0–255). Each count column sums to the pixel count; color images use luminance, not pooled RGB channels. Reports record output shapes and run options. The noise report includes the **observed** mean and standard deviation after clipping. The example above produced a standard deviation of about **11.92** for a requested 12.

### ASCII from the terminal

```sh
# Print a text picture of the editor sample. Quote the ramp to keep the space.
python image_lab.py dither gallery/editor-sample.png --format ascii --columns 40 --background black --ramp " .:-=+*#%@"

# Save an exact 96 × 24 grid and settings without rendering PNGs.
python 02-ordered-dithering/dither.py gallery/editor-sample.png --format ascii --ascii-width 96 --ascii-height 24 --background black --bayer -o text-results
```

The second command writes `text-results/dither/preview.txt` and `report.json`. With these dimensions the text file is **2,327 bytes**. The CLI starts at 80 columns and white paper; use `--background black` for the editor's default. The existing `--ascii-width` option without `--format ascii` still adds a binary text preview alongside the PNGs.

### CLI reference

```text
python image_lab.py COMMAND [IMAGE | --sample] [OPTIONS]
```

| Option | Applies to | Default and behavior |
| --- | --- | --- |
| `IMAGE` or `--sample` | All | An 8-bit grayscale, RGB or RGBA file, or a 720 × 432 generated chart. Choose one. With neither, `noise` uses a 300 × 300 gray field at intensity 100. |
| `-o DIR`, `--output DIR` | All | Save without opening windows. Omit to preview interactively. |
| `--show` | All | Also preview saved results. A graphical Matplotlib backend is required for windows. |
| `--overwrite` | All | Allow replacement of named outputs in a nonempty operation folder. |
| `--format {image,ascii}` | Dither or `hw2` | `image`; `ascii` prints text to stdout or saves it with `-o`. No `--show` in text mode. |
| `--ascii-width N`, `--columns N` | Dither | 1–512 columns. Defaults to 80 in ASCII mode. Optional binary preview in image mode, which requires `-o`. |
| `--ascii-height N`, `--rows N` | ASCII only | 1–512 rows. Omit for shape correction; if auto exceeds 512, reduce columns or set rows. |
| `--ramp TEXT` | ASCII only | `" .:-=+*#%@"`; quote the leading space. |
| `--background {white,black}` | ASCII only | `white` for dark ink, `black` for light ink. Fully transparent areas need no ink before inversion. |
| `--invert`, `--bayer` | ASCII only | Reverse the density scale or use an ordered 4 × 4 threshold map. Both are off by default. |
| `--kernel-size N` | Denoise, sharpen | 7; odd integer from 3 to 63. |
| `--filter {average,median}` | Denoise, sharpen | `median`. Selects the smoothing method. |
| `--amount K` | Sharpen | 0.8; gain from 0 to 100 in `original + K × (original − blurred)`. |
| `--compare` | Sharpen | Also write average-filter variants with gains 0.2, 1, 2 and 3. |
| `--angle DEG` | Rotate | 30; positive angles turn counterclockwise around the pixel-grid center. |
| `--expand` | Rotate | Fit the rotated rectangle. Otherwise the canvas stays fixed. |
| `--sigma S` | Noise | 200; standard deviation from 0 to 10,000 in intensity units. Try 12 for subtle grain. |
| `--seed N` | Noise | 0; non-negative seed for repeatable noise. |

`batch` takes the pixel-operation options, including the binary preview, and reuses the smoothing output from `sharpen` for `denoise`. Run `python image_lab.py rotate --help` for command-specific help. Existing nonempty output folders are refused unless you pass `--overwrite`. That flag does not clean unrelated or old optional files. Keep inputs outside the output folders.

### Python entry points

```python
from imageops.sample import chart
from imageops.denoise import denoise

clean = denoise(chart(), mode="median", size=3)
assert clean.shape == (432, 720, 3)  # OpenCV BGR array
```

Run a script directly with the same options and no subcommand. For instance, `python 05-image-rotation/rotate.py --sample --angle -15 -o direct` writes `direct/rotate/`. Import algorithms from [imageops](imageops/), not the numbered folders.

| Direct script | Import module | Previous path | Legacy CLI |
| --- | --- | --- | --- |
| [01-grayscale/grayscale.py](01-grayscale/grayscale.py) | `imageops.grayscale` | `HW1/HW1.py` | `hw1` |
| [02-ordered-dithering/dither.py](02-ordered-dithering/dither.py) | `imageops.dither` | `HW2/HW2.py` | `hw2` |
| [03-histogram-equalization/equalize.py](03-histogram-equalization/equalize.py) | `imageops.equalize` | `HW3/HW3.py` | `hw3` |
| [04-smoothing-and-sharpening/denoise.py](04-smoothing-and-sharpening/denoise.py) | `imageops.denoise` | Standalone smoothing is new | None |
| [04-smoothing-and-sharpening/sharpen.py](04-smoothing-and-sharpening/sharpen.py) | `imageops.sharpen` | `HW4/HW4.py` | `hw4` |
| [05-image-rotation/rotate.py](05-image-rotation/rotate.py) | `imageops.rotate` | `HW5/HW5.py` | `hw5` |
| [07-gaussian-noise/noise.py](07-gaussian-noise/noise.py) | `imageops.noise` | `HW7/HW7.py` | `hw7` |

The old paths and `HWn.HWn` imports were replaced. Update scripts using the table above. Legacy **commands** such as `python image_lab.py hw5 --angle 90 -o old` and `all` still keep the six original `hwN` output names. Use `batch` for all seven named outputs. There was no exercise number 6.

The numbered folders keep the original data under `examples/`. The former `HW2/output.txt` is [ascii-preview.txt](02-ordered-dithering/examples/ascii-preview.txt). With no input, the direct rotation script and `hw5` use [duck.png](05-image-rotation/examples/duck.png) resized to 500 × 500; the named `rotate` subcommand requires an image or `--sample`. The first four folders' scripts prompt for a filename if run with no arguments.

## Run the editor locally

With the Python dependencies installed:

```sh
python build_gallery.py
python -m http.server 8000 --bind 127.0.0.1 --directory dist
```

Open [the local editor](http://127.0.0.1:8000/). Use HTTP rather than opening the HTML file directly: the editor loads a worker. The builder requires an empty destination; pass another directory as its first argument for a fresh build. The distribution contains **five browser files, one supplied editor PNG and nine generated PNGs**. It does not copy coursework photos, local results or historical binaries.

## Verification and contributions

Run the following from the repository root, after building `dist/`. Node.js 24 runs the filter tests without a package install. The browser suite requires Playwright and Chromium.

```sh
python -m unittest discover -s tests -v
node --test tests/filters.test.cjs
python -m pip install playwright==1.62.0
python -m playwright install chromium
python tests/browser_smoke.py
```

The suites check numerical edge cases, legacy and named CLI output agreement, the static file allowlist and browser behavior at desktop and phone widths. Chromium goes offline after startup, imports generated PNG/JPEG/WebP fixtures, checks error recovery and chained tools, verifies downloaded PNG pixels, and tests exact text dimensions, scrolling, clipboard fallback and TXT bytes. Set `CHROMIUM_PATH` to use an existing browser executable.

For GitHub Pages, select **Settings → Pages → Source: GitHub Actions** and run **Verify and publish Pages** manually on `main`. The [workflow](.github/workflows/pages.yml) runs all three suites before uploading only `dist/`. Pushes to `main` run the checks without deploying.

For a new operation, include a small numerical example, a regression test and any browser/Python differences. Keep GUI calls out of imports. Run the Python source. The historical [PyInstaller archive](archive/pyinstaller/) is not part of the application or deployment; generated metadata can still mention the original paths. The renamed packaging specs are not covered by these tests.

The [editor sample](gallery/editor-sample.png) was supplied for this demo. Inclusion does not grant a separate right to reuse the image. No project-wide license is present in the repository.
