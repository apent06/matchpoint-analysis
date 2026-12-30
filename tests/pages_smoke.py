"""Exercise the exact Pages artifact on a loopback server, with optional README captures."""
import argparse
import os
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from playwright.sync_api import expect, sync_playwright


def test_site(browser, base, captures):
    errors = []
    for width in (1280, 390):
        page = browser.new_page(viewport={"width": width, "height": 960})
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on("request", lambda req: errors.append(req.url) if not req.url.startswith(base) else None)
        page.goto(base)
        expect(page.locator("#mode-pill")).to_contain_text("Synthetic demo")
        expect(page.locator("#data-note")).to_contain_text("480 matches")
        expect(page.locator("#p1 option")).to_have_count(8)
        expect(page.locator("#as-of")).to_have_attribute("readonly", "")
        expect(page.locator("#greeting")).to_contain_text("Alex Morgan and Jordan Reyes")
        page.get_by_role("button", name="Have they played before?").click()
        expect(page.locator("#answer-text")).to_contain_text("recorded meetings")
        expect(page.locator(".turn .followup")).to_contain_text("What about clay?")
        question = page.get_by_role("textbox", name="Ask a question")
        if width == 1280:
            question.fill("What about clay?")
            question.press("Enter")
        else:
            page.locator(".turn .followup").click()
        expect(page.locator("#answer-text")).to_contain_text("on clay")
        expect(page.locator("#answer-text")).to_contain_text("6–0")
        expect(page.locator(".turn .followup")).to_have_count(1)
        expect(page.locator(".turn .followup")).to_contain_text("Who is favored on clay?")
        expect(page.locator("#analysis-mode")).not_to_contain_text("Qwen")
        expect(page.locator(".turn")).to_have_count(2)
        expect(page.locator("#surface")).to_have_value("Clay")
        if captures and width == 1280:
            page.evaluate("window.scrollTo(0, 0)")
            page.screenshot(path=str(captures / "chat.png"))
        page.locator("#answer-text .citation").last.click()
        expect(page.locator(".turn-source[open]")).to_have_count(1)
        page.get_by_role("button", name="Compare courts").click()
        expect(page.locator(".court-row")).to_have_count(3)
        if captures and width == 1280:
            page.locator("#courts").screenshot(path=str(captures / "courts.png"))
        assert page.evaluate("document.documentElement.scrollWidth") <= width
        if width < 780:
            page.locator("#toggle-setup").click()
        page.locator("#p2").select_option("demo-05")
        expect(page.locator(".turn")).to_have_count(0)
        expect(page.locator("#greeting")).to_contain_text("Taylor Brooks")
        page.get_by_role("button", name="Recent form").click()
        expect(page.locator("#answer-text")).to_contain_text("Taylor Brooks")
        page.get_by_role("button", name="Model", exact=True).click()
        expect(page.locator("#answer-text")).to_contain_text("1500 Elo")
        page.close()
    assert not errors, errors


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("site", type=Path)
    parser.add_argument("--captures", type=Path)
    args = parser.parse_args()
    if args.captures:
        args.captures.mkdir(parents=True, exist_ok=True)
    assert {p.name for p in args.site.iterdir()} == {
        "index.html", "fixture.js", "ball.svg", "app.js", "style.css", "demo.js"}
    handler = partial(SimpleHTTPRequestHandler, directory=str(args.site))
    with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server, sync_playwright() as pw:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            browser = pw.chromium.launch(channel=os.getenv("BROWSER_CHANNEL"))
            test_site(browser, f"http://127.0.0.1:{server.server_port}/", args.captures)
            browser.close()
        finally:
            server.shutdown()
    print("Pages desktop and mobile checks passed")
