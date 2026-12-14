"""Проверка вкладок агро и виртуальной сетки/карты кабинета."""

from pathlib import Path
from playwright.sync_api import sync_playwright

OUT = Path("audit/tabs")
OUT.mkdir(parents=True, exist_ok=True)

with sync_playwright() as play:
    browser = play.chromium.launch(headless=True)
    page = browser.new_page(viewport={"width": 1366, "height": 768})
    errors: list[str] = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    page.goto("http://127.0.0.1:8000/agro", wait_until="load")
    page.wait_for_timeout(2200)
    for index, tab in enumerate(["Поле", "Диагностика", "Техника"], start=1):
        page.get_by_role("tab", name=tab).first.click()
        page.wait_for_timeout(800)
        page.screenshot(path=str(OUT / f"agro-{index}-{tab}.jpg"), type="jpeg", quality=72)

    page.goto("http://127.0.0.1:8000/workspace?demo=1", wait_until="load")
    page.wait_for_timeout(2500)
    page.locator(".side-link", has_text="Проекты").first.click()
    page.wait_for_timeout(1000)
    page.get_by_role("button", name="Снимки").first.click()
    page.wait_for_timeout(1400)
    page.screenshot(path=str(OUT / "ws-photos.jpg"), type="jpeg", quality=72)
    page.locator(".side-link", has_text="Инструменты").first.click()
    page.wait_for_timeout(900)
    page.locator(".tool-card", has_text="Карта").first.click()
    page.wait_for_timeout(1800)
    page.screenshot(path=str(OUT / "ws-map.jpg"), type="jpeg", quality=72)
    print("errors", [e[:140] for e in errors[:6]])
    browser.close()
