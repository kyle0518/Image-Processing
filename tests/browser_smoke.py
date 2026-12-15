"""Exercise the static editor, offline workflow and Python gallery under /dist/."""
import base64
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import os
from pathlib import Path
import struct
from threading import Thread

from playwright.sync_api import expect, sync_playwright


ROOT = Path(__file__).resolve().parents[1]


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def ready(page):
    expect(page.locator("#savePNG")).to_be_enabled()
    expect(page.locator("#workspace")).to_have_attribute("aria-busy", "false")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")


def choose(page, name):
    button = page.locator(f"#tools button[data-tool='{name}']")
    button.click()
    expect(button).to_have_attribute("aria-pressed", "true")
    ready(page)


def check_divider(page, slider, stage):
    for key, percent in (("Home", "0"), ("End", "100")):
        page.locator(slider).press(key)
        expect(page.locator(slider)).to_have_value(percent)
        position = page.locator(stage).evaluate("e => e.style.getPropertyValue('--split')")
        assert position == percent + "%"


def saved_pixels(page, width, height):
    with page.expect_download() as pending:
        page.locator("#savePNG").click()
    name = pending.value.suggested_filename
    assert name.startswith("image-lab-") and name.endswith(".png")
    png = pending.value.path().read_bytes()
    assert png[:8] == b"\x89PNG\r\n\x1a\n"
    assert struct.unpack(">II", png[16:24]) == (width, height)
    return png


def fixture(page, mime):
    return base64.b64decode(page.evaluate("""mime => {
        const canvas = document.createElement('canvas');
        canvas.width = 3;
        canvas.height = 2;
        const ctx = canvas.getContext('2d');
        const data = new Uint8ClampedArray([1,2,3,4,5,6].flatMap(v => [v, 20, 60, 255]));
        ctx.putImageData(new ImageData(data, 3, 2), 0, 0);
        return canvas.toDataURL(mime).split(',')[1];
    }""", mime))


def check_files(page):
    def upload(name, contents, mime="image/png"):
        page.locator("#file").set_input_files({"name": name, "mimeType": mime, "buffer": contents})

    png = fixture(page, "image/png")
    with page.expect_file_chooser() as picker:
        page.locator("#browse").click()
    picker.value.set_files({"name": "測試.png", "mimeType": "image/png", "buffer": png})
    expect(page.locator("#filename")).to_have_text("測試.png")
    expect(page.locator("#inputSize")).to_have_text("3 × 2")
    ready(page)
    choose(page, "rotate")
    page.locator("[data-angle='90']").click()
    page.locator("#interpolation").select_option("nearest")
    ready(page)
    expect(page.locator("#outputSize")).to_have_text("2 × 3")
    # The saved image must contain the full rotated pixels, even in Input view.
    page.locator("button[data-view=original]").click()
    result = saved_pixels(page, 2, 3)
    reds = page.evaluate("""async bytes => {
        const img = await createImageBitmap(new Blob([new Uint8Array(bytes)], {type: 'image/png'}));
        const canvas = document.createElement('canvas');
        canvas.width = img.width;
        canvas.height = img.height;
        const ctx = canvas.getContext('2d');
        ctx.drawImage(img, 0, 0);
        img.close();
        return [...ctx.getImageData(0, 0, 2, 3).data].filter((_, i) => i % 4 === 0);
    }""", list(result))
    assert reds == [3, 6, 2, 5, 1, 4], reds

    huge = bytearray(png)
    huge[16:20] = struct.pack(">I", 9000)
    for name, contents, warning in (
        ("not.png", b"<svg/>", "nonanimated"),
        ("truncated.png", png[:33], "could not decode"),
        ("huge.png", bytes(huge), "too large"),
    ):
        upload(name, contents)
        expect(page.locator("#warning")).to_contain_text(warning)
        expect(page.locator("#filename")).to_have_text("測試.png")
        ready(page)
    assert saved_pixels(page, 2, 3) == result

    upload("photo.jpg", fixture(page, "image/jpeg"), "image/jpeg")
    expect(page.locator("#filename")).to_have_text("photo.jpg")
    ready(page)
    page.evaluate("""bytes => {
        const dt = new DataTransfer();
        dt.items.add(new File([new Uint8Array(bytes)], 'dropped.webp', {type: 'image/webp'}));
        const zone = document.querySelector('#dropzone');
        for (const kind of ['dragover', 'drop']) {
            zone.dispatchEvent(new DragEvent(kind, {dataTransfer: dt, bubbles: true, cancelable: true}));
        }
    }""", list(fixture(page, "image/webp")))
    expect(page.locator("#filename")).to_have_text("dropped.webp")
    expect(page.locator("#dropHint")).to_be_hidden()
    expect(page.locator("#warning")).to_be_hidden()
    ready(page)
    page.locator("#sample").click()
    expect(page.locator("#filename")).to_have_text("Editor sample")
    expect(page.locator("#inputSize")).to_have_text("359 × 720")
    ready(page)


def grid(page, columns, rows):
    expect(page.locator("#downloadText")).to_be_enabled()
    expect(page.locator("#outputSize")).to_have_text(f"{columns} × {rows} chars")
    text = page.locator("#art").text_content()
    lines = text.split("\n")
    assert len(lines) == rows and all(len(line) == columns for line in lines)
    assert text.isascii() and "\r" not in text
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    # Check rendered line count, not just the bytes. A wide row never soft-wraps.
    assert page.locator("#art").evaluate("""(pre, rows) => {
        const style = getComputedStyle(pre);
        return style.whiteSpace === 'pre'
            && Math.abs(pre.offsetHeight - parseFloat(style.lineHeight) * rows) < 2;
    }""", rows)
    return text


def download_text(page, expected):
    with page.expect_download() as pending:
        page.locator("#downloadText").click()
    assert pending.value.suggested_filename == "image-lab-dither.txt"
    assert pending.value.path().read_bytes() == expected.encode("ascii")


def check_text(page, width):
    original = page.locator("#sourceCanvas").evaluate("c => c.toDataURL()")
    page.locator("button[data-format=ascii]").click()
    expect(page.locator("#textStage")).to_be_visible()
    expect(page.locator("#levels")).to_be_hidden()
    expect(page.locator("#savePNG")).to_be_hidden()
    expect(page.locator("#rows")).to_be_disabled()
    initial = grid(page, 64, 64)
    assert len(set(initial)) > 5
    if os.getenv("SCREENSHOT_DIR"):
        page.screenshot(path=Path(os.environ["SCREENSHOT_DIR"]) / f"ascii-{width}.png", full_page=True)
    page.locator("#columns").fill("31")
    grid(page, 31, 31)
    page.locator("#autoRows").uncheck()
    page.locator("#rows").fill("3")
    page.locator("#columns").fill("197")
    wide = grid(page, 197, 3)
    page.locator("#fitText").click()
    assert page.locator("#textStage").evaluate("""stage => {
        stage.scrollLeft = 260;
        return stage.scrollWidth > stage.clientWidth && stage.scrollLeft > 0;
    }""")
    assert grid(page, 197, 3) == wide
    download_text(page, wide)
    page.locator("#fitText").click()
    page.locator("#columns").fill("5")
    page.locator("#rows").fill("111")
    tall = grid(page, 5, 111)
    assert tall.endswith(" ")
    download_text(page, tall)
    page.locator("#columns").fill("37")
    page.locator("#rows").fill("19")
    page.locator("#ramp").fill(" .#")
    plain = grid(page, 37, 19)
    page.locator("#bayer").check()
    dithered = grid(page, 37, 19)
    assert dithered != plain
    page.locator("#invert").check()
    assert grid(page, 37, 19) != dithered
    page.locator("#invert").uncheck()
    assert grid(page, 37, 19) == dithered
    page.locator("#bayer").uncheck()
    assert grid(page, 37, 19) == plain

    # Test the Clipboard API and the permission-denied/manual selection path.
    page.evaluate("""() => Object.defineProperty(navigator, 'clipboard', {
        configurable: true, value: {writeText: async text => {window.savedText = text;}}
    })""")
    page.locator("#copyText").click()
    expect(page.locator("#status")).to_have_text("Text copied.")
    assert page.evaluate("window.savedText") == plain
    page.evaluate("""() => Object.defineProperty(navigator, 'clipboard', {
        configurable: true, value: {writeText: async () => {throw new Error('Denied');}}
    })""")
    page.locator("#copyText").click()
    expect(page.locator("#status")).to_contain_text("Text selected")
    assert page.evaluate("getSelection().toString()") == plain
    page.locator("#textStage").press("Control+a")
    assert page.evaluate("getSelection().toString()") == plain

    for key, invalid, valid in (("rows", "513", "19"), ("columns", "0", "37"), ("ramp", "字", " .#")):
        page.locator("#" + key).fill(invalid)
        expect(page.locator("#warning")).to_be_visible()
        expect(page.locator("#downloadText")).to_be_disabled()
        page.locator("#" + key).fill(valid)
        assert grid(page, 37, 19) == plain
    assert page.locator("#sourceCanvas").evaluate("c => c.toDataURL()") == original
    page.locator("button[data-format=image]").click()
    ready(page)
    expect(page.locator("#levels")).to_be_visible()
    expect(page.locator("#downloadText")).to_be_hidden()
    assert page.locator("#sourceCanvas").evaluate("c => c.toDataURL()") == original

    # Opaque black, opaque white, half-transparent black, fully transparent.
    png = base64.b64decode(page.evaluate("""() => {
        const c = document.createElement('canvas');
        c.width = 4;
        c.height = 1;
        const data = new Uint8ClampedArray([0,0,0,255, 255,255,255,255, 0,0,0,128, 255,255,255,0]);
        c.getContext('2d').putImageData(new ImageData(data, 4, 1), 0, 0);
        return c.toDataURL().split(',')[1];
    }"""))
    page.locator("#file").set_input_files({"name": "alpha.png", "mimeType": "image/png", "buffer": png})
    expect(page.locator("#inputSize")).to_have_text("4 × 1")
    ready(page)
    page.locator("button[data-format=ascii]").click()
    page.locator("#columns").fill("4")
    page.locator("#rows").fill("1")
    page.locator("#ramp").fill(" #")
    page.locator("#background").select_option("white")
    assert grid(page, 4, 1) == "# # "
    download_text(page, "# # ")
    page.locator("#background").select_option("black")
    assert grid(page, 4, 1) == " #  "
    page.locator("#selectText").click()
    assert page.evaluate("getSelection().toString()") == " #  "
    page.locator("#resetRamp").click()
    page.locator("#autoRows").check()
    page.locator("#columns").fill("32")
    grid(page, 32, 4)
    page.locator("button[data-format=image]").click()
    page.locator("#sample").click()
    expect(page.locator("#filename")).to_have_text("Editor sample")
    ready(page)
    assert page.locator("#sourceCanvas").evaluate("c => c.toDataURL()") == original


def check_editor(page):
    expect(page.locator("#inputSize")).to_have_text("359 × 720")
    expect(page.locator("#outputSize")).to_have_text("359 × 720")
    expect(page.locator("#levels")).to_have_value("4")
    page.locator("#levels").select_option("2")
    ready(page)
    assert page.locator("#resultCanvas").evaluate("""canvas => {
        const ctx = canvas.getContext('2d');
        return ctx.getImageData(0, 0, canvas.width, canvas.height).data.every((x, i) => i % 4 === 3 || x === 0 || x === 255);
    }""")
    check_divider(page, "#divider", "#workspace")
    for view in ("original", "result", "split"):
        page.locator(f"button[data-view='{view}']").click()
        expect(page.locator("#workspace")).to_have_attribute("data-view", view)
        assert page.locator("#divider").is_enabled() == (view == "split")

    choose(page, "denoise")
    page.locator("#filter").select_option("average")
    page.locator("#kernel").select_option("9")
    ready(page)
    choose(page, "sharpen")
    page.locator("#amount").fill("2.1")
    ready(page)
    choose(page, "grayscale")
    page.locator("#mode").select_option("luma")
    ready(page)
    choose(page, "equalize")
    page.locator("#strength").fill("0")
    ready(page)
    assert page.evaluate("document.querySelector('#sourceCanvas').toDataURL() === document.querySelector('#resultCanvas').toDataURL()")
    choose(page, "noise")
    page.locator("#seed").fill("-1")
    expect(page.locator("#warning")).to_contain_text("Seed")
    expect(page.locator("#savePNG")).to_be_disabled()
    expect(page.locator("#workspace")).to_have_attribute("aria-busy", "false")
    page.locator("#seed").fill("7")
    ready(page)
    noise = saved_pixels(page, 359, 720)
    page.locator("#seed").fill("8")
    page.locator("#seed").fill("7")
    ready(page)
    assert saved_pixels(page, 359, 720) == noise
    choose(page, "rotate")
    page.locator("#expand").uncheck()
    ready(page)
    expect(page.locator("#outputSize")).to_have_text("359 × 720")
    page.locator("#expand").check()
    page.locator("[data-angle='90']").click()
    ready(page)
    expect(page.locator("#outputSize")).to_have_text("720 × 359")
    saved_pixels(page, 720, 359)
    page.locator("#apply").click()
    expect(page.locator("#inputSize")).to_have_text("720 × 359")
    expect(page.locator("#status")).to_contain_text("Applied steps: 1")
    choose(page, "dither")
    saved_pixels(page, 720, 359)
    page.locator("#revert").click()
    expect(page.locator("#inputSize")).to_have_text("359 × 720")
    ready(page)
    assert page.evaluate("document.querySelector('#sourceCanvas').toDataURL() === document.querySelector('#resultCanvas').toDataURL()")
    check_files(page)


def check_reference(page):
    page.locator("#reference summary").click()
    buttons = page.locator("#choices button")
    expect(buttons).to_have_count(7)
    for i, name in enumerate(("mean", "binary", "four", "equalized", "sharpened", "rotated", "noisy")):
        buttons.nth(i).click()
        expect(buttons.nth(i)).to_have_attribute("aria-pressed", "true")
        expect(page.locator("#after")).to_have_attribute("src", name + ".png")
        page.locator("#after").evaluate("(img) => img.decode()")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    check_divider(page, "#split", "#comparison")
    expect(page.locator("#command")).to_have_text("python image_lab.py noise source.png --sigma 24 --seed 7 -o results")
    with page.expect_download() as pending:
        page.locator("#download").click()
    assert pending.value.path().read_bytes() == (ROOT / "dist/noisy.png").read_bytes()


def smoke(browser, url, width, height):
    page = browser.new_page(viewport={"width": width, "height": height})
    page.set_default_timeout(10000)
    errors, requests = [], []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.on("request", lambda req: requests.append((req.method, req.url)) if req.url.startswith("http") else None)
    page.route("**/*", lambda route: route.continue_()
               if route.request.url.startswith(url) else route.abort())
    page.goto(url)
    ready(page)
    if os.getenv("SCREENSHOT_DIR"):
        page.screenshot(path=Path(os.environ["SCREENSHOT_DIR"]) / f"lab-{width}.png", full_page=True)
    before = requests.copy()
    page.context.set_offline(True)
    check_text(page, width)
    check_editor(page)
    assert requests == before, "editing, file import and export must not make HTTP requests"
    page.context.set_offline(False)
    check_reference(page)
    assert all(method == "GET" and path.startswith(url) for method, path in requests)
    assert not errors, errors
    page.close()
    print(f"Editor + ASCII offline + reference gallery {width}x{height}: OK")


if __name__ == "__main__":
    handler = partial(QuietHandler, directory=ROOT)
    with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server, sync_playwright() as p:
        Thread(target=server.serve_forever, daemon=True).start()
        browser = p.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"))
        try:
            for size in [(1240, 920), (390, 844), (320, 640)]:
                smoke(browser, f"http://127.0.0.1:{server.server_port}/dist/", *size)
        finally:
            browser.close()
            server.shutdown()
