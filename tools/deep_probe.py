"""Разведка глубоких экранов кабинета: кликает по разделам и сохраняет скриншоты."""

from pathlib import Path
from playwright.sync_api import sync_playwright

OUT = Path("audit/deep2")
OUT.mkdir(parents=True, exist_ok=True)

JS_BUTTONS = """(root) => Array.from(document.querySelectorAll(root + ' button'))
  .map((b) => b.textContent.trim().replace(/\\s+/g, ' ').slice(0, 30))
  .filter(Boolean)"""

with sync_playwright() as play:
    browser = play.chromium.launch(headless=True)
    page = browser.new_page(viewport={"width": 1366, "height": 768})
    errors: list[str] = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    page.goto("http://127.0.0.1:8000/workspace?demo=1", wait_until="load")
    page.wait_for_timeout(3500)
    page.screenshot(path=str(OUT / "00-home.jpg"), type="jpeg", quality=68)
    print("HOME:", page.evaluate(JS_BUTTONS, ".home, .topbar"))

    for index, label in enumerate(["Проекты", "Отчёты", "Инструменты", "Настройки", "Диагностика"], start=1):
        locator = page.locator(".side-link", has_text=label).first
        if locator.count() == 0:
            print("нет раздела", label)
            continue
        locator.click()
        page.wait_for_timeout(1200)
        buttons = page.evaluate(JS_BUTTONS, ".workspace-content")
        print(f"[{label}]", " | ".join(buttons[:24]))
        page.screenshot(path=str(OUT / f"{index:02d}-{label}.jpg"), type="jpeg", quality=68)

    print("errors:", [e[:160] for e in errors[:8]])
    browser.close()
