"""Проверка картографического интерфейса: карта, спутник, 3D-местность."""

from pathlib import Path
from playwright.sync_api import sync_playwright

OUT = Path("audit/map")
OUT.mkdir(parents=True, exist_ok=True)
LAS = Path(r"C:\Users\Sultan\AppData\Local\Temp\opencode\demo-field.las")


def shot(page, name: str):
    page.wait_for_timeout(700)
    page.screenshot(path=str(OUT / f"{name}.jpg"), type="jpeg", quality=72)


with sync_playwright() as play:
    browser = play.chromium.launch(
        headless=False,
        args=["--use-angle=d3d11", "--use-gl=angle", "--enable-webgl", "--ignore-gpu-blocklist"],
    )
    page = browser.new_page(viewport={"width": 1366, "height": 900})
    errors: list[str] = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    page.goto("http://127.0.0.1:8000/workspace?demo=1", wait_until="load")
    page.wait_for_timeout(3000)
    page.locator(".side-link", has_text="Инструменты").first.click()
    page.wait_for_timeout(800)
    page.locator(".tool-card", has_text="Карта").first.click()
    page.wait_for_timeout(3500)
    print("map tiles", page.locator(".leaflet-tile-loaded").count(), "points", page.locator(".geo-map-point").count())
    print("map status", page.locator(".geo-map-status").count(), "tabs", page.locator(".map-tabs button").count())
    shot(page, "01-map")

    page.locator(".map-tabs button", has_text="Спутник").first.click()
    page.wait_for_timeout(3500)
    print("sat tiles", page.locator(".leaflet-tile-loaded").count())
    shot(page, "02-satellite")

    page.locator(".map-tabs button", has_text="3D-местность").first.click()
    page.wait_for_timeout(1200)
    shot(page, "03-terrain-empty")

    page.set_input_files("#terrain-file", str(LAS))
    page.wait_for_selector(".terrain-canvas canvas", timeout=20000)
    page.wait_for_timeout(2500)
    print("terrain hud", page.locator(".terrain-hud").inner_text().replace("\n", " | "))
    print("terrain tools", page.locator(".terrain-tools button").all_inner_texts())
    shot(page, "04-terrain-las")
    page.locator(".terrain-tools button", has_text="Интенсивность").click()
    page.wait_for_timeout(500)
    shot(page, "05-terrain-intensity")
    print("meta", page.locator(".terrain-meta").inner_text().replace("\n", " | ")[:260])

    # мобильная ширина
    page.set_viewport_size({"width": 390, "height": 844})
    page.wait_for_timeout(1200)
    print("mobile overflow", page.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth"))
    shot(page, "06-terrain-mobile")
    page.locator(".map-tabs button", has_text="Карта").first.click()
    page.wait_for_timeout(2500)
    print("mobile map overflow", page.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth"))
    shot(page, "07-map-mobile")

    print("errors", [e[:160] for e in errors[:10]])
    browser.close()
