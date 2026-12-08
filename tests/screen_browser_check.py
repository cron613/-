"""Screen Director integration check, including file:// loading after module split.

Requires Playwright + Chromium. Set MIA_CHROMIUM to use an existing executable.
Run: python tests/screen_browser_check.py
"""

import json
import os
from pathlib import Path
import struct
import tempfile

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]


def main():
    with sync_playwright() as p, tempfile.TemporaryDirectory() as folder:
        executable = os.environ.get("MIA_CHROMIUM")
        browser = p.chromium.launch(
            **({"executable_path": executable} if executable else {}),
            headless=True,
            args=["--no-sandbox", "--disable-dev-shm-usage"],
        )
        page = browser.new_page(viewport={"width": 1600, "height": 1100})
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on("requestfailed", lambda request: errors.append(request.url))
        page.goto((ROOT / "screen-studio" / "index.html").as_uri())
        page.wait_for_function("document.fonts.status === 'loaded'")
        assert page.locator("#scenes button").count() == 7
        assert page.evaluate("document.fonts.check('16px Mia')")
        assert page.locator("#stage").evaluate("e => e.clientHeight") > 100

        inspect = "window.MIA_SCREEN_DIRECTOR.inspect()"
        before = page.evaluate(inspect)
        request = {
            "schema": "mia.screen-actions",
            "version": 1,
            "commands": [
                {"op": "set", "scene": "prologue", "values": {"text_size": 32}}
            ],
        }
        page.locator("#aiBtn").click()
        page.locator("#aiRequest").fill(json.dumps(request))
        page.locator("#aiValidate").click()
        page.wait_for_function(
            "JSON.parse(document.getElementById('aiResult').value).dry_run === true"
        )
        assert page.evaluate(inspect)["revision"] == before["revision"]
        page.locator("#aiApply").click()
        page.wait_for_function(
            "JSON.parse(document.getElementById('aiResult').value).applied === true"
        )
        assert page.evaluate(inspect)["settings"]["text_size"] == 32
        page.locator("#aiClose").click()
        page.locator("#undo").click()
        assert page.evaluate(inspect)["revision"] == before["revision"]
        page.locator("#redo").click()
        assert page.evaluate(inspect)["settings"]["text_size"] == 32

        page.locator("#draft").click()
        page.reload()
        page.wait_for_function("document.fonts.status === 'loaded'")
        assert page.evaluate(inspect)["settings"]["text_size"] == 32
        with page.expect_download() as downloaded:
            page.locator("#export").click()
        exported = Path(folder) / "director.json"
        downloaded.value.save_as(exported)
        document = json.loads(exported.read_text())
        assert document["scenes"]["prologue"]["text_size"] == 32

        document["scenes"]["lab"]["text_size"] = 36
        exported.write_text(json.dumps(document))
        page.locator("#jsonInput").set_input_files(exported)
        page.wait_for_function("doc.scenes.lab.text_size === 36")
        page.locator('[data-mia-scene="lab"]').click()
        assert page.evaluate(inspect)["settings"]["text_size"] == 36
        with page.expect_download() as downloaded:
            page.locator("#downloadPng").click()
        png = Path(folder) / "preview.png"
        downloaded.value.save_as(png)
        data = png.read_bytes()
        assert data[:8] == b"\x89PNG\r\n\x1a\n"
        assert struct.unpack(">II", data[16:24]) == (1280, 720)
        assert not errors, errors
        browser.close()
        print(
            "Screen Director passed: file loading, font, AI validate/apply, undo/redo, save/reload, JSON import/export, PNG."
        )


if __name__ == "__main__":
    main()
