"""Снимки оставшихся разделов для визуальной проверки (desktop 2560 и mobile 390)."""

from pathlib import Path
from playwright.sync_api import sync_playwright

OUT = Path("audit/gallery")
OUT.mkdir(parents=True, exist_ok=True)
BASE = "http://127.0.0.1:8000"

with sync_playwright() as play:
    browser = play.chromium.launch(headless=True, args=["--enable-webgl", "--ignore-gpu-blocklist"])
    page = browser.new_page(viewport={"width": 2560, "height": 1440})
    errors: list[str] = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)

    for name, route in [("documents", "/documents"), ("console", "/console")]:
        page.goto(BASE + route, wait_until="load")
        page.wait_for_timeout(2600)
        page.screenshot(path=str(OUT / f"desk-{name}.jpg"), type="jpeg", quality=58)

    page.goto(BASE + "/workspace?demo=1", wait_until="load")
    page.wait_for_timeout(2200)
    page.locator(".side-link", has_text="Материалы").first.click()
    page.wait_for_timeout(1500)
    page.screenshot(path=str(OUT / "desk-materials.jpg"), type="jpeg", quality=58)

    page.goto(BASE + "/app", wait_until="load")
    page.wait_for_timeout(1600)
    page.get_by_role("button", name="Открыть пример").first.click()
    page.wait_for_timeout(5000)
    page.screenshot(path=str(OUT / "desk-result.jpg"), type="jpeg", quality=58)

    page.set_viewport_size({"width": 390, "height": 844})
    for name, route in [("landing", "/"), ("agro", "/agro"), ("workspace", "/workspace?demo=1"), ("app", "/app"), ("documents", "/documents"), ("console", "/console")]:
        page.goto(BASE + route, wait_until="load")
        page.wait_for_timeout(1800 if route != "/" else 2600)
        page.screenshot(path=str(OUT / f"mob-{name}.jpg"), type="jpeg", quality=62)
    print("errors", [e[:120] for e in errors[:6]])
    browser.close()
