"""Обход оставшихся подразделов: настройки, материалы проекта, режимы пульта."""

from pathlib import Path
from playwright.sync_api import sync_playwright

OUT = Path("audit/more")
OUT.mkdir(parents=True, exist_ok=True)


def shot(page, name: str) -> None:
    page.wait_for_timeout(900)
    page.screenshot(path=str(OUT / f"{name}.jpg"), type="jpeg", quality=68)


with sync_playwright() as play:
    browser = play.chromium.launch(headless=True)
    page = browser.new_page(viewport={"width": 1366, "height": 768})
    errors: list[str] = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    page.goto("http://127.0.0.1:8000/workspace?demo=1", wait_until="load")
    page.wait_for_timeout(3000)

    page.locator(".side-link", has_text="Настройки").first.click()
    page.wait_for_timeout(1000)
    for index, label in enumerate(["Интерфейс", "Обновления", "Резервные копии", "Расширения", "Модели"]):
        try:
            page.locator(".section-subnav button", has_text=label).first.click(timeout=4000)
            shot(page, f"set-{index}-{label}")
        except Exception as exc:
            print("settings fail", label, str(exc)[:80])

    try:
        page.locator(".side-link", has_text="Проекты").first.click()
        page.wait_for_timeout(1000)
        page.locator(".project-subnav button", has_text="Снимки").first.click()
        page.wait_for_timeout(1400)
        for index, label in enumerate(["Разбор кадра", "Разметка", "Импорт", "Очередь"]):
            page.locator(".materials-subnav button", has_text=label).first.click(timeout=4000)
            shot(page, f"mat-{index}-{label}")
    except Exception as exc:
        print("materials fail", str(exc)[:120])

    try:
        page.goto("http://127.0.0.1:8000/console", wait_until="load")
        page.wait_for_timeout(2500)
        for index, label in enumerate(["Схема", "Рельеф", "Атлас"]):
            page.locator(".k3-map-picker button, .k3-map-source button", has_text=label).first.click(timeout=4000)
            page.wait_for_timeout(1600)
            shot(page, f"con-{index}-{label}")
    except Exception as exc:
        print("console fail", str(exc)[:120])

    print("errors:", [e[:140] for e in errors[:8]])
    browser.close()
