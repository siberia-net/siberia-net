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
    "integrations": "/workspace?section=integrations",
    "box": "/workspace?section=box",
}
SIZES = [(320, 568), (390, 844), (768, 1024), (960, 540), (1024, 768), (1280, 720), (1366, 768), (1536, 864), (1920, 1080), (2560, 1440), (3440, 1440), (3840, 2160), (5120, 1440)]
SHOT_WIDTHS = {320, 1366, 2560}


def audit_page(page, name: str, base: str, out: Path) -> dict:
    errors: list[str] = []
    sizes: dict[str, dict] = {}
    page.on("pageerror", lambda err: errors.append(str(err)))
    page.on("console", lambda msg: errors.append(msg.text) if msg.type == "error" else None)
    page.goto(base + PAGES[name], wait_until="domcontentloaded")
    page.locator(".pf-content .pf-panel, .pf-content h1").first.wait_for()
    if page.get_by_role("button", name="Закрыть мастер").count():
        raise RuntimeError("Завершите мастер первого запуска в тестовом профиле")
    for width, height in SIZES:
        page.set_viewport_size({"width": width, "height": height})
        page.wait_for_timeout(200)
        page.evaluate("() => new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(resolve)))")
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
        sizes[f"{width}x{height}"] = metrics
        if width in SHOT_WIDTHS:
            page.screenshot(path=str(out / f"{name}-{width}.png"), full_page=False, animations="disabled")
    return {"page": name, "errors": errors, "sizes": sizes}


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
        context = browser.new_context(
            viewport={"width": 1366, "height": 900}, reduced_motion="reduce", service_workers="block"
        )
        boot = context.request.get(args.base + "/api/platform/boot").json()
        demo = next((item for item in boot["enterprises"] if item["is_demo"]), None)
        if not demo:
            raise RuntimeError("Сначала откройте учебное хозяйство в тестовом профиле")
        context.add_init_script(
            f"localStorage.setItem('kardon:enterprise', {json.dumps(demo['id'])})"
        )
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
    return int(bool(bad))


if __name__ == "__main__":
    raise SystemExit(main())
