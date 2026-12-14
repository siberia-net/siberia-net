"""Скриншоты глубоких экранов KARDON: вкладки агро, разделы кабинета, результат анализа.

Запуск: python tools/audit_views.py --out audit/views
"""

from __future__ import annotations

import argparse
from pathlib import Path

from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8000"
SIZES = [(1366, 768), (2560, 1440)]

AGRO_TABS = ["Поле", "Диагностика", "Техника", "Экономика", "Отчёты"]
WORKSPACE = ["Projects", "Materials", "Reports", "Tools", "Settings", "Diagnostics"]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default="audit/views")
    parser.add_argument("--only", default="agro,workspace,analyzer")
    args = parser.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    only = set(args.only.split(","))

    with sync_playwright() as play:
        browser = play.chromium.launch(headless=True, args=["--enable-webgl", "--ignore-gpu-blocklist"])
        page = browser.new_page(viewport={"width": 1366, "height": 768})
        errors: list[str] = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on("console", lambda message: errors.append(message.text) if message.type == "error" else None)

        def shoot(name: str) -> None:
            for width, height in SIZES:
                page.set_viewport_size({"width": width, "height": height})
                page.wait_for_timeout(600)
                page.screenshot(path=str(out / f"{name}-{width}.jpg"), type="jpeg", quality=72)
            page.set_viewport_size({"width": 1366, "height": 768})

        if "agro" in only:
            page.goto(f"{BASE}/agro", wait_until="load")
            page.wait_for_timeout(1500)
            for index, tab in enumerate(AGRO_TABS, start=1):
                page.get_by_role("tab", name=tab).first.click()
                page.wait_for_timeout(900)
                shoot(f"agro-{index}")

        if "workspace" in only:
            page.goto(f"{BASE}/workspace", wait_until="load")
            page.wait_for_timeout(1800)
            for index, label in enumerate(WORKSPACE, start=1):
                button = page.locator(".side-link", has_text=label).first
                if button.count() == 0:
                    print(f"нет пункта {label}")
                    continue
                button.click()
                page.wait_for_timeout(900)
                shoot(f"ws-{index}")

        if "analyzer" in only:
            page.goto(f"{BASE}/app", wait_until="load")
            page.wait_for_timeout(1500)
            page.get_by_role("button", name="Открыть пример").first.click()
            page.wait_for_timeout(6000)
            shoot("analyzer-result")
            page.get_by_role("button", name="Объекты").first.click()
            page.wait_for_timeout(800)
            page.get_by_role("button", name="Открыть пример").first.click()
            page.wait_for_timeout(6000)
            shoot("analyzer-objects")

        if errors:
            print("ошибки:")
            for message in errors[:15]:
                print("  " + message[:200])
        browser.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
