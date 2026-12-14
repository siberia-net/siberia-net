"""Проверка раздела Настройки → Модели (Model Manager)."""

from pathlib import Path
from playwright.sync_api import sync_playwright

OUT = Path("audit/models")
OUT.mkdir(parents=True, exist_ok=True)

with sync_playwright() as play:
    browser = play.chromium.launch(headless=True)
    page = browser.new_page(viewport={"width": 1366, "height": 1000})
    errors: list[str] = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    page.goto("http://127.0.0.1:8000/workspace?demo=1", wait_until="load")
    page.wait_for_timeout(2500)
    page.locator(".side-link", has_text="Настройки").first.click()
    page.wait_for_timeout(800)
    page.locator(".section-subnav button", has_text="Модели").first.click()
    page.wait_for_selector(".models-catalog-row", timeout=15000)
    page.wait_for_timeout(600)
    print("rows", page.locator(".models-catalog-row").count(), "kits", page.locator(".models-kit").count())
    print("system", page.locator(".models-system").inner_text().replace("\n", " | ")[:200])
    print("kit", page.locator(".models-kit").first.inner_text().replace("\n", " | ")[:220])
    page.screenshot(path=str(OUT / "01-models.jpg"), type="jpeg", quality=72)

    first = page.locator(".models-catalog-row").first
    first.locator("button", has_text="Проверить SHA-256").click()
    page.wait_for_selector(".models-notice", timeout=15000)
    page.wait_for_timeout(1200)
    print("notice", page.locator(".models-notice").inner_text()[:160])
    print("badge", first.locator(".model-badge").inner_text())
    first.locator("button", has_text="Размещение").click()
    page.wait_for_selector(".models-plan", timeout=8000)
    print("plan", page.locator(".models-plan").first.inner_text()[:140])
    page.wait_for_timeout(400)
    page.screenshot(path=str(OUT / "02-models-verified.jpg"), type="jpeg", quality=72)

    page.set_viewport_size({"width": 390, "height": 844})
    page.wait_for_timeout(800)
    print("mobile overflow", page.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth"))
    page.screenshot(path=str(OUT / "03-models-mobile.jpg"), type="jpeg", quality=72)
    print("errors", [e[:160] for e in errors[:8]])
    browser.close()
