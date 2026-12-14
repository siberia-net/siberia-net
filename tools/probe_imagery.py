"""Проверка импорта локального спутникового снимка и наложения на карту."""

from pathlib import Path
from playwright.sync_api import sync_playwright

OUT = Path("audit/imagery")
OUT.mkdir(parents=True, exist_ok=True)
PNG = Path(r"C:\Users\Sultan\AppData\Local\Temp\opencode\field-sat.png")

with sync_playwright() as play:
    browser = play.chromium.launch(headless=True)
    page = browser.new_page(viewport={"width": 1366, "height": 950})
    errors: list[str] = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    page.on("dialog", lambda dialog: dialog.accept())
    page.goto("http://127.0.0.1:8000/workspace?demo=1", wait_until="load")
    page.wait_for_timeout(2500)
    page.locator(".side-link", has_text="Инструменты").first.click()
    page.wait_for_timeout(700)
    page.locator(".tool-card", has_text="Карта").first.click()
    page.wait_for_timeout(1200)
    page.locator(".map-tabs button", has_text="Спутник").first.click()
    page.wait_for_selector(".imagery", timeout=10000)
    page.wait_for_timeout(2500)

    page.set_input_files("#imagery-file", str(PNG))
    page.get_by_label("Название снимка").fill("Снимок поля, июнь")
    page.locator(".imagery-bounds summary").click()
    inputs = page.locator(".imagery-bounds-grid input")
    for index, value in enumerate(["10.95", "-63.85", "10.96", "-63.84"]):
        inputs.nth(index).fill(value)
    page.locator(".imagery-form button[type=submit]").click()
    page.wait_for_selector(".imagery-item", timeout=10000)
    page.wait_for_timeout(1800)
    print("items", page.locator(".imagery-item").count())
    print("item", page.locator(".imagery-item").first.inner_text().replace("\n", " | ")[:200])
    layers = page.locator(".leaflet-image-layer")
    print("overlay layers", layers.count())
    if layers.count():
        print("overlay size", layers.first.evaluate("el => el.naturalWidth + 'x' + el.naturalHeight + ' ' + el.style.width + 'x' + el.style.height"))
    page.screenshot(path=str(OUT / "01-imagery-bound.jpg"), type="jpeg", quality=72)

    page.locator(".imagery-toggle input").first.uncheck()
    page.wait_for_timeout(600)
    print("layers after hide", page.locator(".leaflet-image-layer").count())
    page.locator(".imagery-toggle input").first.check()
    page.wait_for_timeout(600)
    print("layers after show", page.locator(".leaflet-image-layer").count())

    page.set_viewport_size({"width": 390, "height": 844})
    page.wait_for_timeout(900)
    print("mobile overflow", page.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth"))
    page.screenshot(path=str(OUT / "02-imagery-mobile.jpg"), type="jpeg", quality=72)

    page.locator(".imagery-item-actions button", has_text="Удалить").first.click()
    page.wait_for_timeout(1200)
    print("items after delete", page.locator(".imagery-item").count())
    print("errors", [e[:160] for e in errors[:8]])
    browser.close()
