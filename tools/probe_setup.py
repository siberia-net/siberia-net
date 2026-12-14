"""Проверка мастера первого запуска."""

from pathlib import Path
from playwright.sync_api import sync_playwright

OUT = Path("audit/setup")
OUT.mkdir(parents=True, exist_ok=True)

with sync_playwright() as play:
    browser = play.chromium.launch(headless=True)
    page = browser.new_page(viewport={"width": 1366, "height": 900})
    errors: list[str] = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    page.goto("http://127.0.0.1:8000/workspace?demo=1&setup=1", wait_until="load")
    page.wait_for_selector(".setup-panel", timeout=15000)
    page.wait_for_selector(".setup-kit", timeout=15000)
    page.wait_for_timeout(700)
    print("title", page.locator("#setup-title").inner_text())
    print("system", page.locator(".setup-system").inner_text().replace("\n", " | ")[:200])
    print("kits", page.locator(".setup-kit").count(), page.locator(".setup-kit").first.inner_text().replace("\n", " | ")[:160])
    print("cta", page.locator(".setup-actions .btn-primary").inner_text())
    page.screenshot(path=str(OUT / "01-setup.jpg"), type="jpeg", quality=72)

    page.locator(".setup-actions .btn-primary").click()
    page.wait_for_selector(".setup-done", timeout=60000)
    page.wait_for_timeout(600)
    print("done", page.locator(".setup-done").inner_text().replace("\n", " | ")[:220])
    page.screenshot(path=str(OUT / "02-setup-done.jpg"), type="jpeg", quality=72)
    page.locator(".setup-done .btn-primary").click()
    page.wait_for_timeout(500)
    print("closed", page.locator(".setup-panel").count())

    page.set_viewport_size({"width": 390, "height": 844})
    page.goto("http://127.0.0.1:8000/workspace?demo=1&setup=1", wait_until="load")
    page.wait_for_selector(".setup-kit", timeout=15000)
    page.wait_for_timeout(600)
    print("mobile overflow", page.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth"))
    page.screenshot(path=str(OUT / "03-setup-mobile.jpg"), type="jpeg", quality=72)
    print("errors", [e[:160] for e in errors[:8]])
    browser.close()
