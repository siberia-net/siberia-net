"""Compact Playwright audit for KARDON workspace (overflow, console, key screens).

Usage: python tools/ui_final_audit.py --base http://127.0.0.1:8000 --out E:\\KARDON_WORK\\shots
Requires PLAYWRIGHT_BROWSERS_PATH (defaults to E:\\CACHE\\ms-playwright).
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", r"E:\CACHE\ms-playwright")

from playwright.sync_api import sync_playwright  # noqa: E402

PAGES = {
    "farm": "/workspace",
    "production": "/workspace?section=farm&tab=production",
    "equipment": "/workspace?section=equipment",
    "land": "/workspace?section=land",
    "memory": "/workspace?section=memory",
    "settings": "/workspace?section=settings",
}
SIZES = [(320, 568), (390, 844), (768, 1024), (1280, 720), (1366, 768), (1920, 1080), (2560, 1440), (3440, 1440), (3840, 2160), (5120, 1440)]
SHOT_SIZES = {("farm", 320), ("farm", 768), ("farm", 1366), ("farm", 2560), ("farm", 3440), ("farm", 5120),
              ("memory", 320), ("memory", 1366), ("memory", 2560), ("production", 1366), ("equipment", 1366),
              ("land", 1366), ("settings", 1366), ("settings", 2560)}


def audit_page(page, name: str, base: str, out: Path) -> dict:
    report = {"page": name, "errors": [], "sizes": {}}
    errors: list[str] = report["errors"]
    page.on("pageerror", lambda err: errors.append(str(err)))
    page.on("console", lambda msg: errors.append(msg.text) if msg.type == "error" else None)
    for width, height in SIZES:
        page.set_viewport_size({"width": width, "height": height})
        page.goto(base + PAGES[name], wait_until="load")
        page.wait_for_timeout(1500 if name in {"land", "farm", "settings"} else 900)
        metrics = page.evaluate(
            """() => {
              const vw = document.documentElement.clientWidth;
              const bad = [];
              for (const el of document.querySelectorAll('body *')) {
                const r = el.getBoundingClientRect();
                const visible = el.offsetParent !== null;
                if (visible && r.width > 0 && r.right > vw + 2 && getComputedStyle(el).position !== 'fixed') {
                  const cls = typeof el.className === 'string' ? el.className.split(' ')[0] : '';
                  bad.push(el.tagName.toLowerCase() + (cls ? '.' + cls : ''));
                }
              }
              const visibleControls = [...document.querySelectorAll('main button, main summary, main a.pf-btn')].filter(e => e.offsetParent !== null);
              return {
                overflow_px: document.documentElement.scrollWidth - document.documentElement.clientWidth,
                body_height: document.documentElement.scrollHeight,
                overflow_items: [...new Set(bad)].slice(0, 8),
                buttons: visibleControls.length,
                button_labels: visibleControls.map(e => (e.innerText || '').trim().replace(/\\s+/g, ' ').slice(0, 32)).filter(Boolean).slice(0, 24),
                sections: [...document.querySelectorAll('.pf-nav .pf-nav-item span')].map(e => e.innerText.trim()),
              };
            }"""
        )
        report["sizes"][f"{width}x{height}"] = metrics
        if (name, width) in SHOT_SIZES:
            page.screenshot(path=str(out / f"{name}-{width}.png"), full_page=False)
    return report


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", default="http://127.0.0.1:8000")
    parser.add_argument("--out", default=r"E:\KARDON_WORK\shots")
    args = parser.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    reports = []
    with sync_playwright() as play:
        browser = play.chromium.launch(headless=True, args=["--enable-webgl", "--ignore-gpu-blocklist"])
        context = browser.new_context(viewport={"width": 1366, "height": 900})
        page = context.new_page()
        page.goto(args.base + "/workspace", wait_until="load")
        page.wait_for_timeout(2600)
        start = page.get_by_role("button", name="Начать работу")
        if start.count():
            start.first.click(force=True)
            page.wait_for_timeout(900)
        boot = context.request.get(args.base + "/api/platform/boot").json()
        demo = next((item for item in boot.get("enterprises", []) if item.get("is_demo")), None)
        if not demo:
            page.get_by_role("button", name="Открыть демо-хозяйство").first.click(force=True)
            page.wait_for_timeout(4500)
            boot = context.request.get(args.base + "/api/platform/boot").json()
            demo = next((item for item in boot.get("enterprises", []) if item.get("is_demo")), None)
        if demo:
            page.evaluate("(id) => window.localStorage.setItem('kardon:enterprise', id)", demo["id"])
            page.reload(wait_until="load")
            page.wait_for_timeout(1800)
        for name in PAGES:
            page = context.new_page()
            reports.append(audit_page(page, name, args.base, out))
            page.close()
        browser.close()
    out_json = out / "audit.json"
    out_json.write_text(json.dumps(reports, ensure_ascii=False, indent=2), encoding="utf-8")
    bad = []
    for rep in reports:
        for size, item in rep["sizes"].items():
            if item["overflow_px"] > 1:
                bad.append({"page": rep["page"], "size": size, "overflow_px": item["overflow_px"], "items": item["overflow_items"]})
        if rep["errors"]:
            bad.append({"page": rep["page"], "errors": rep["errors"][:5]})
    summary = {
        "pages": len(reports),
        "nav": reports[0]["sizes"]["1366x768"]["sections"],
        "buttons_1366": {rep["page"]: rep["sizes"]["1366x768"]["buttons"] for rep in reports},
        "issues": bad[:12],
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
