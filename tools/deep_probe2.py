"""Обход глубоких экранов кабинета: проверка, проект, инструменты."""

from pathlib import Path
from playwright.sync_api import sync_playwright

OUT = Path("audit/deep3")
OUT.mkdir(parents=True, exist_ok=True)


def shot(page, name: str) -> None:
    page.wait_for_timeout(900)
    page.screenshot(path=str(OUT / f"{name}.jpg"), type="jpeg", quality=68)
    width = page.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
    print(f"{name}: overflow={width}")


with sync_playwright() as play:
    browser = play.chromium.launch(headless=True)
    page = browser.new_page(viewport={"width": 1366, "height": 768})
    errors: list[str] = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    page.goto("http://127.0.0.1:8000/workspace?demo=1", wait_until="load")
    page.wait_for_timeout(3000)

    page.locator(".side-link", has_text="Проекты").first.click()
    page.wait_for_timeout(1200)
    try:
        page.get_by_role("button", name="Продолжить проверку").first.click()
        shot(page, "01-review")
    except Exception as exc:
        print("review fail", str(exc)[:120])

    try:
        page.locator(".side-link", has_text="Проекты").first.click()
        page.wait_for_timeout(1000)
        page.get_by_role("button", name="Обзор").first.click()
        page.wait_for_timeout(1000)
        tabs = page.locator(".project-subnav button, .workspace-content [role=tab]")
        names = [tabs.nth(i).inner_text().strip() for i in range(min(tabs.count(), 8))]
        print("project tabs:", names)
        for index, name in enumerate(names[:6]):
            tabs.nth(index).click()
            shot(page, f"02-project-{index}")
    except Exception as exc:
        print("project tabs fail", str(exc)[:160])

    for index, tool in enumerate(["Сравнить кадры", "Карта", "Студия"]):
        try:
            page.locator(".side-link", has_text="Инструменты").first.click()
            page.wait_for_timeout(900)
            page.locator(".tool-card", has_text=tool).first.click()
            shot(page, f"03-tool-{index}")
        except Exception as exc:
            print("tool fail", tool, str(exc)[:120])

    print("errors:", [e[:150] for e in errors[:8]])
    browser.close()
