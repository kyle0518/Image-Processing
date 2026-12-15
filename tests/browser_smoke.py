"""Optional: build_gallery.py first, then run this file with Playwright."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import os
from pathlib import Path
from threading import Thread

from playwright.sync_api import expect, sync_playwright


ROOT = Path(__file__).resolve().parents[1]


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def smoke(browser, url, width, height):
    page = browser.new_page(viewport={"width": width, "height": height})
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.route("**/*", lambda route: route.continue_()
               if route.request.url.startswith(url) else route.abort())
    page.goto(url)
    buttons = page.get_by_role("button")
    expect(buttons).to_have_count(7)
    for i, name in enumerate(("mean", "binary", "four", "equalized", "sharpened", "rotated", "noisy")):
        buttons.nth(i).click()
        expect(buttons.nth(i)).to_have_attribute("aria-pressed", "true")
        expect(page.locator("#after")).to_have_attribute("src", name + ".png")
        page.locator("#after").evaluate("(img) => img.decode()")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        if i == 2 and os.getenv("SCREENSHOT_DIR"):
            page.screenshot(path=Path(os.environ["SCREENSHOT_DIR"]) / f"lab-{width}.png", full_page=True)
    slider = page.get_by_role("slider")
    slider.press("Home")
    expect(slider).to_have_value("0")
    slider.press("End")
    expect(slider).to_have_value("100")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    assert page.locator("#comparison").evaluate("e => e.style.getPropertyValue('--split')") == "100%"
    expect(page.locator("#command")).to_contain_text("--sigma 24 --seed 7")
    with page.expect_download() as pending:
        page.locator("#download").click()
    assert pending.value.path().read_bytes() == (ROOT / "dist/noisy.png").read_bytes()
    assert not errors, errors
    page.close()
    print(f"Gallery {width}x{height}: OK")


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
