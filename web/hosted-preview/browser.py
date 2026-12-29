import os
from pathlib import Path
from threading import Thread
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from functools import partial
import sys
import json
import time
from urllib.request import urlopen

from playwright.sync_api import sync_playwright, expect
from junction.evidence import verify

root = Path(__file__).resolve().parent / "site"
production = "--production" in sys.argv


def run(url):
    expected = os.environ.get("GITHUB_SHA")
    if production:
        for attempt in range(15):
            try:
                with urlopen(url+"source.json?check="+str(time.time()), timeout=10) as stream:
                    if json.load(stream)["commit"] == expected:
                        break
            except OSError:
                pass
            if attempt == 14:
                raise AssertionError("Deployed source revision mismatch")
            time.sleep(2)
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": 1440, "height": 900}, accept_downloads=True)
        errors = []
        page.on("pageerror", lambda err: errors.append(str(err)))
        page.goto(url)
        page.set_default_timeout(30000)
        verdict = page.locator("#verdict")
        expect(verdict).to_have_text("Unresolved")
        expect(page.locator("#views canvas")).to_have_count(2)
        expect(page.locator("#views canvas").first).to_have_attribute("width", "640")
        page.locator("#filter").select_option("speed")
        page.locator("#list .row").first.click()
        expect(verdict).to_have_text("speed")
        expect(page.locator("#refs button")).to_have_count(2)
        page.locator("#refs button").first.click()
        expect(page.locator("#views article.evidence")).to_have_count(1)
        page.locator("#log").click()
        expect(verdict).to_have_text("Red entry supported")
        page.locator("#camera").click()
        expect(verdict).to_have_text("Unresolved")
        page.locator("#next").click()
        assert page.locator("#import").count() == page.locator("#challenge").count() == 0
        with page.expect_download(predicate=lambda d: d.suggested_filename == "review.jr") as dossier:
            with page.expect_download(predicate=lambda d: d.suggested_filename == "public.key") as key:
                page.locator("#download").click()
        payload = verify(Path(dossier.value.path()).read_bytes(), Path(key.value.path()).read_bytes())
        assert payload["report"]["events"]
        page.set_viewport_size({"width": 390, "height": 844})
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        assert not errors, errors
        print("Actual generated paired replay: camera/log, event references, signed download verified, private controls absent, mobile.")
        browser.close()


if __name__ == "__main__":
    if production:
        run("https://aneesh495.github.io/junction-replay/")
    else:
        server = ThreadingHTTPServer(("127.0.0.1", 0), partial(SimpleHTTPRequestHandler, directory=root))
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            run(f"http://127.0.0.1:{server.server_port}/")
        finally:
            server.shutdown()
