"""Exercise the installed studio against the local HTTP API with Chromium."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from threading import Thread

from playwright.sync_api import sync_playwright, expect

from junction.server import Studio
from junction.store import Store
from junction.__main__ import sample
from junction.evidence import verify


def run(browser, server, root):
    page = browser.new_page(viewport={"width": 1440, "height": 900}, accept_downloads=True)
    errors = []
    page.on("pageerror", lambda err: errors.append(str(err)))
    page.goto(server.origin + "/#" + server.token)
    page.set_default_timeout(15000)
    verdict = page.locator("#verdict")
    expect(verdict).to_have_text("Unresolved")
    expect(page.locator("#views canvas")).to_have_count(2)
    expect(page.locator("#views canvas").first).to_have_attribute("width", "640")
    if len(sys.argv) > 1:
        page.screenshot(path=sys.argv[1], full_page=True)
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
    page.locator("#challenge").click()
    page.locator("#kind").select_option("signal")
    page.locator("#color").select_option("amber")
    page.locator("#reason").fill("Observed reflection, recheck this frame")
    before = page.locator("#caseID").inner_text()
    page.locator("#edit .solid").click()
    expect(page.locator("#caseID")).not_to_have_text(before)
    with page.expect_download(predicate=lambda item: item.suggested_filename == "review.jr") as download:
        page.locator("#download").click()
    data = Path(download.value.path()).read_bytes()
    result = verify(data, server.store.public)
    assert result["review"][0]["color"] == "amber"
    page.locator("#challenge").click()
    page.locator("#kind").select_option("mask")
    canvas = page.locator("#footprint")
    expect(canvas).to_have_attribute("width", "640")
    for x, y in [(20,20),(62,56)]:
        canvas.click(position={"x": x, "y": y})
    page.locator("#reason").fill("Mask missed area")
    before = page.locator("#caseID").inner_text()
    page.locator("#edit .solid").click()
    expect(page.locator("#caseID")).not_to_have_text(before)
    with page.expect_download(predicate=lambda item: item.suggested_filename == "review.jr") as download:
        page.locator("#download").click()
    result = verify(Path(download.value.path()).read_bytes(), server.store.public)
    assert result["review"][-1]["kind"] == "mask"
    with page.expect_download(predicate=lambda item: item.suggested_filename == "west.mkv") as clip:
        page.locator("#clips button").first.click()
    from junction.media import decode
    movie = Path(clip.value.path()).read_bytes()
    frames = list(decode(movie, [640, 384]))
    mask = result["review"][-1]
    x,y,w,h = mask["rect"]
    image = frames[int(mask["frame"].split(":")[1])][-1]
    assert not image[y:y+h,x:x+w].any()
    out = root/"inputs"
    sample(server.store, out)
    page.locator("#import").click()
    page.locator("#config").set_input_files(out/"camera.json")
    page.locator("[data-name=west]").set_input_files(out/"west.mkv")
    page.locator("[data-name=east]").set_input_files(out/"east.mkv")
    page.locator("#phase").set_input_files(out/"log.json")
    page.locator("#load .solid").click()
    expect(verdict).to_have_text("Red entry supported")
    assert not errors, errors
    print("Browser: paired replay, review, signed download and media import passed")


if __name__ == "__main__":
    with TemporaryDirectory() as tmp, sync_playwright() as pw:
        root = Path(tmp)
        chrome = Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
        browser = pw.chromium.launch(executable_path=str(chrome) if chrome.exists() else None)
        with Studio(Store(root/"private"), 0) as server:
            thread = Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                run(browser, server, root)
            finally:
                server.shutdown()
                browser.close()
