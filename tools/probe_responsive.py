"""Компактная проверка адаптивности: переполнение по ширинам и маршрутам."""

import json
from pathlib import Path
from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8000"
SIZES = [(320, 568), (390, 844), (1920, 1080), (2560, 1440), (3440, 1440), (3840, 2160)]
ROUTES = ["/", "/agro", "/documents", "/app", "/console", "/workspace?demo=1"]
SHOTS = Path("audit/responsive")
SHOTS.mkdir(parents=True, exist_ok=True)

with sync_playwright() as play:
    browser = play.chromium.launch(headless=True, args=["--enable-webgl", "--ignore-gpu-blocklist"])
    page = browser.new_page(viewport={"width": 1366, "height": 900})
    errors: list[str] = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    report = {}
    for width, height in SIZES:
        page.set_viewport_size({"width": width, "height": height})
        row = {}
        for route in ROUTES:
            page.goto(BASE + route, wait_until="load")
            page.wait_for_timeout(1400 if route != "/" else 2200)
            overflow = page.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
            wide = page.evaluate(
                """() => {
                  const vw = document.documentElement.clientWidth;
                  const bad = [];
                  for (const el of document.querySelectorAll('body *')) {
                    const r = el.getBoundingClientRect();
                    if (r.width > 0 && r.right > vw + 2 && getComputedStyle(el).position !== 'fixed') {
                      const tag = el.tagName.toLowerCase() + (el.className && typeof el.className === 'string' ? '.' + el.className.split(' ')[0] : '');
                      if (!bad.includes(tag)) bad.push(tag);
                    }
                  }
                  return bad.slice(0, 4);
                }"""
            )
            row[route] = {"overflow": overflow, "wide": wide}
            if width in (2560, 3440) and route in ("/", "/agro", "/workspace?demo=1", "/app"):
                name = (route.strip("/") or "landing").replace("?demo=1", "").replace("/", "-")
                page.screenshot(path=str(SHOTS / f"{name}-{width}.jpg"), type="jpeg", quality=62)
        report[f"{width}x{height}"] = row
        print(f"{width}x{height}", json.dumps(row, ensure_ascii=False))
    print("errors", [e[:120] for e in errors[:6]])
    browser.close()
