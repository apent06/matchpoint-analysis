"""Optional Playwright browser smoke check: start the app first, then run this file.

Install: python -m pip install playwright ; python -m playwright install chromium
Run:     python tests/browser_smoke.py
"""
import os
from playwright.sync_api import sync_playwright, expect

with sync_playwright() as pw:
    browser=pw.chromium.launch(headless=True,channel=os.getenv("BROWSER_CHANNEL"))
    desktop=browser.new_page(viewport={"width":1400,"height":1000})
    errors=[]
    desktop.on("pageerror",lambda err:errors.append(str(err)))
    desktop.goto("http://127.0.0.1:8001",wait_until="networkidle")
    assert desktop.title()=="MatchPoint Analysis"
    assert desktop.locator(".brand").inner_text()=="MatchPoint Analysis"
    desktop.locator("#p1 option").first.wait_for(state="attached")
    expect(desktop.locator("#greeting")).to_contain_text("Hi!")
    expect(desktop.locator("#starter")).to_be_enabled()
    desktop.locator("#surface").select_option("Clay")
    desktop.get_by_role("button",name="Compare courts").click()
    desktop.locator("#output").wait_for(state="visible",timeout=30000)
    status=desktop.request.get("http://127.0.0.1:8001/api/status").json()
    answer=desktop.locator("#answer-text").inner_text().lower()
    if status["synthetic"]:
        assert "fictional" in answer
    else:
        assert "fictional" not in answer and "Local data" in desktop.locator("#mode-pill").inner_text()
        assert desktop.locator("#prob1").inner_text().endswith("%")
        probabilities = [float(desktop.locator("#prob"+str(i)).inner_text().rstrip("%")) for i in (1,2)]
        assert round(sum(probabilities), 2) == 100, probabilities
        assert desktop.locator("#data-date").inner_text()==status["latest_match"]
    assert desktop.locator(".court-row").count()==3
    assert desktop.locator(".streak span").count()==20
    desktop.locator("#answer-text .citation").first.click()
    target=desktop.locator("#answer-text .citation").first.get_attribute("href")
    assert desktop.locator(target).get_attribute("open") is not None
    desktop.locator('[data-q="What is their head-to-head record?"]').click()
    expect(desktop.locator(".turn")).to_have_count(2)
    desktop.locator("#output").wait_for(state="visible",timeout=30000)
    if not status["llm_configured"]:
        assert "meetings" in desktop.locator("#answer-text").inner_text()
    assert desktop.locator("#answer-text .citation").count()>0
    desktop.locator("#question").fill("What about grass?")
    desktop.locator("#question").press("Enter")
    expect(desktop.locator(".turn")).to_have_count(3)
    expect(desktop.locator("#surface")).to_have_value("Grass")
    if not status["llm_configured"]:
        expect(desktop.locator("#answer-text")).to_contain_text("meetings")
        expect(desktop.locator("#answer-text")).to_contain_text("on grass")
    desktop.locator("#clear").click()
    expect(desktop.locator(".turn")).to_have_count(0)
    expect(desktop.locator("#output")).to_be_hidden()
    if not status["synthetic"]:
        desktop.locator("#tour").select_option("WTA")
        expect(desktop.locator("#p2 option").first).to_contain_text("WTA")
        desktop.locator("#question").fill("Who is favored?")
        desktop.locator("#submit").click()
        expect(desktop.locator(".turn")).to_have_count(1)
        expect(desktop.locator("#prob1")).to_contain_text("%")
        if status.get("local_suggestions"):
            suggestion = desktop.locator(".turn .followup")
            expect(suggestion).to_contain_text("Ask next")
            suggestion.click()
            expect(desktop.locator(".turn")).to_have_count(2)
        desktop.locator("#query1").fill("zzzzzzzz")
        expect(desktop.locator("#submit")).to_be_disabled()
        expect(desktop.locator(".turn")).to_have_count(0)
    assert not errors,errors
    mobile=browser.new_page(viewport={"width":390,"height":844},device_scale_factor=1,is_mobile=True,has_touch=True)
    mobile.goto("http://127.0.0.1:8001",wait_until="networkidle")
    mobile.locator("#p1 option").first.wait_for(state="attached")
    mobile.locator("#toggle-setup").click()
    expect(mobile.locator("#surface")).to_be_visible()
    mobile.locator("#surface").select_option("Grass")
    mobile.locator("#toggle-setup").click()
    mobile.get_by_role("button",name="Compare courts").click()
    mobile.locator("#output").wait_for(state="visible",timeout=30000)
    assert mobile.evaluate("document.documentElement.scrollWidth")<=391
    mobile.set_viewport_size({"width":320,"height":740})
    assert mobile.evaluate("document.documentElement.scrollWidth")<=320
    if not status["synthetic"]:
        # Exercise the other tour and the original autocomplete and prediction flow.
        desktop.goto("http://127.0.0.1:8001/predictor",wait_until="domcontentloaded")
        for field, name in (("#p1","Swiatek"),("#p2","Sabalenka")):
            desktop.locator(field).fill(name)
            desktop.locator(".acname").filter(has_text=name).first.click(timeout=5000)
        with desktop.expect_response("**/predict?*") as reply:
            desktop.locator("#go").click()
        assert reply.value.ok, reply.value.text()
        assert 0 < reply.value.json()["p1_win_probability"] < 1
        desktop.locator("#out").get_by_text("%",exact=False).first.wait_for(timeout=5000)
        assert not errors, errors
    print("Desktop/mobile browser smoke checks passed.")
    browser.close()
