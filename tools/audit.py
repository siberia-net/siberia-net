"""Визуальный аудит KARDON: скриншоты, переполнение, ошибки консоли, скелет DOM.

Запуск:
  python tools/audit.py --out audit/after --sizes 390x844,2560x1440
  python tools/audit.py --skeleton /agro --skeleton-depth 7
  python tools/audit.py --gpu --sizes 2560x1440   # WebGL на физической видеокарте
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from playwright.sync_api import sync_playwright

ROUTES = ["/", "/agro", "/app", "/workspace", "/documents", "/console"]
SIZES = [
    ("320x568", 320, 568),
    ("375x812", 375, 812),
    ("390x844", 390, 844),
    ("430x932", 430, 932),
    ("768x1024", 768, 1024),
    ("1024x768", 1024, 768),
    ("1280x720", 1280, 720),
    ("1366x768", 1366, 768),
    ("1440x900", 1440, 900),
    ("1920x1080", 1920, 1080),
    ("2560x1440", 2560, 1440),
    ("3440x1440", 3440, 1440),
    ("3840x2160", 3840, 2160),
    ("5120x1440", 5120, 1440),
]

SKELETON_JS = """
(maxDepth) => {
  const lines = [];
  const walk = (el, depth) => {
    if (depth > maxDepth) return;
    const tag = el.tagName.toLowerCase();
    if (['script', 'style', 'svg', 'path', 'source'].includes(tag)) return;
    const cls = typeof el.className === 'string' && el.className.trim()
      ? '.' + el.className.trim().split(/\\s+/).join('.') : '';
    const own = Array.from(el.childNodes)
      .filter((n) => n.nodeType === 3).map((n) => n.textContent.trim()).join(' ').slice(0, 48);
    lines.push('  '.repeat(depth) + tag + cls + (own ? ' «' + own + '»' : ''));
    for (const child of el.children) walk(child, depth + 1);
  };
  walk(document.body, 0);
  return lines.join('\\n');
}
"""

MEASURE_JS = """
() => {
  const doc = document.documentElement;
  const clipped = [];
  for (const el of document.querySelectorAll('button, a, input, select, textarea')) {
    const box = el.getBoundingClientRect();
    if (box.width === 0 && box.height === 0) continue;
    if (box.right > doc.clientWidth + 1 || box.left < -1) {
      clipped.push((el.className || el.tagName) + ' ' + Math.round(box.left) + '..' + Math.round(box.right));
    }
  }
  const canvas = document.querySelector('canvas');
  const wide = [];
  for (const el of document.querySelectorAll('body *')) {
    const box = el.getBoundingClientRect();
    if (box.width === 0 || box.height === 0) continue;
    if (box.right > doc.clientWidth + 1) {
      const cls = typeof el.className === 'string' && el.className ? '.' + el.className.trim().split(/\\s+/).join('.') : '';
      wide.push(el.tagName.toLowerCase() + cls + ' right=' + Math.round(box.right) + ' w=' + Math.round(box.width));
    }
    if (wide.length >= 8) break;
  }
  let gl = null;
  if (canvas) {
    const context = canvas.getContext('webgl2') || canvas.getContext('webgl');
    if (context) {
      const ext = context.getExtension('WEBGL_debug_renderer_info');
      gl = ext ? context.getParameter(ext.UNMASKED_RENDERER_WEBGL) : 'webgl';
    }
  }
  return {
    scrollWidth: doc.scrollWidth,
    clientWidth: doc.clientWidth,
    scrollHeight: doc.scrollHeight,
    overflowX: doc.scrollWidth - doc.clientWidth,
    clipped: clipped.slice(0, 8),
    wide: wide,
    renderer: gl,
    dpr: window.devicePixelRatio,
  };
}
"""


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", default="http://127.0.0.1:8000")
    parser.add_argument("--routes", default=",".join(ROUTES))
    parser.add_argument("--sizes", default="390x844,1366x768,2560x1440")
    parser.add_argument("--dpr", type=float, default=1.0)
    parser.add_argument("--out", default="audit/shots")
    parser.add_argument("--skeleton", default="")
    parser.add_argument("--skeleton-depth", type=int, default=7)
    parser.add_argument("--gpu", action="store_true", help="включить аппаратный WebGL (ANGLE D3D11)")
    parser.add_argument("--full", action="store_true", help="скриншот всей страницы")
    parser.add_argument("--fps", action="store_true", help="измерить частоту кадров страницы и сцены")
    parser.add_argument("--wait", type=int, default=1200)
    args = parser.parse_args()

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    routes = [r for r in args.routes.split(",") if r]
    sizes = []
    for item in args.sizes.split(","):
        name, width, height = item.partition("x")
        sizes.append((item, int(name), int(height)))

    args_list = [
        "--enable-webgl",
        "--ignore-gpu-blocklist",
        "--enable-gpu-rasterization",
    ]
    if args.gpu:
        args_list += ["--use-angle=d3d11", "--use-gl=angle", "--disable-gpu-sandbox"]

    report: list[dict] = []
    with sync_playwright() as play:
        browser = play.chromium.launch(headless=not args.gpu, args=args_list)
        context = browser.new_context(device_scale_factor=args.dpr)
        page = context.new_page()
        errors: list[str] = []
        page.on("console", lambda message: errors.append(message.text) if message.type == "error" else None)
        page.on("pageerror", lambda error: errors.append(str(error)))

        if args.skeleton:
            for route in args.skeleton.split(","):
                page.goto(args.base + route, wait_until="load")
                page.wait_for_timeout(args.wait)
                text = page.evaluate(SKELETON_JS, args.skeleton_depth)
                name = (route.strip("/") or "home") + ".txt"
                (out / name).write_text(text, encoding="utf-8")
                print(f"skeleton {route} -> {out / name}")
            browser.close()
            return 0

        for route in routes:
            page.goto(args.base + route, wait_until="load")
            page.wait_for_timeout(args.wait)
            name = route.strip("/") or "home"
            for label, width, height in sizes:
                page.set_viewport_size({"width": width, "height": height})
                page.wait_for_timeout(500)
                metrics = page.evaluate(MEASURE_JS)
                file = out / f"{name}-{label}.jpg"
                page.screenshot(path=str(file), type="jpeg", quality=72, full_page=args.full)
                report.append({"route": route, "size": label, "file": str(file), **metrics})
                print(
                    f"{route:11} {label:10} overflowX={metrics['overflowX']:5} "
                    f"h={metrics['scrollHeight']:6} clipped={len(metrics['clipped'])} "
                    f"gl={metrics['renderer']}"
                )
                for item in metrics["wide"][:4]:
                    print("      wide: " + item)
                for item in metrics["clipped"][:4]:
                    print("      clipped: " + item)
                if args.fps:
                    page.wait_for_timeout(2500)
                    measured = page.evaluate(
                        """() => new Promise((resolve) => {
                            let frames = 0;
                            const start = performance.now();
                            const step = () => {
                                frames += 1;
                                if (performance.now() - start < 3000) requestAnimationFrame(step);
                                else {
                                    const tier = document.querySelector('.living-field-tier');
                                    resolve({
                                        raf: Math.round(frames / ((performance.now() - start) / 1000)),
                                        tier: tier ? tier.textContent.trim() : null,
                                        hidden: document.hidden,
                                    });
                                }
                            };
                            requestAnimationFrame(step);
                        })"""
                    )
                    print(f"      fps: rAF={measured['raf']} scene='{measured['tier']}' hidden={measured['hidden']}")
        if errors:
            print("console errors:")
            for message in errors[:20]:
                print("  " + message[:200])
        (out / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        browser.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
