#!/usr/bin/env python3
"""Measure scroll smoothness: frame intervals while wheel-scrolling the page.

  python3 tests/scroll_perf.py [URL] [--cpu N]

Serves the repo when no URL is given. Scrolls top to bottom with mouse-wheel steps under CPU
throttling (default 4x, like a mid-range laptop on battery) and reports frame timing from
requestAnimationFrame. Headless Chromium composites in software, so absolute numbers are worse
than a real GPU; compare runs against each other.
"""

from __future__ import annotations

import sys

from playwright.sync_api import sync_playwright

sys.path.insert(0, __file__.rsplit("/", 1)[0])
import test_site  # noqa: E402

JS_START = """() => { window.__f = []; let last = performance.now();
  const tick = (t) => { window.__f.push(t - last); last = t; if (window.__run) requestAnimationFrame(tick); };
  window.__run = true; requestAnimationFrame(tick); }"""


def main(argv: list[str]) -> None:
    url = next((a for a in argv if a.startswith("http")), None)
    cpu = int(argv[argv.index("--cpu") + 1]) if "--cpu" in argv else 4
    srv = None
    if not url:
        srv, url = test_site.serve()
    try:
        with sync_playwright() as p:
            b = p.chromium.launch()
            for w, h in ((3440, 1440), (1440, 900), (390, 844)):
                page = b.new_page(viewport={"width": w, "height": h})
                page.goto(url + "/", wait_until="networkidle")
                page.evaluate("document.fonts.ready")
                cdp = page.context.new_cdp_session(page)
                cdp.send("Emulation.setCPUThrottlingRate", {"rate": cpu})
                page.mouse.move(w / 2, h / 2)
                page.wait_for_timeout(500)
                page.evaluate(JS_START)
                for _ in range(60):
                    page.mouse.wheel(0, 180)
                    page.wait_for_timeout(16)
                page.wait_for_timeout(400)
                f = page.evaluate("window.__run = false, window.__f.slice(2)")
                f.sort()
                n = len(f)
                p95 = f[int(n * .95)] if n else 0
                janky = sum(1 for x in f if x > 33.4)
                print(f"{w}px cpu{cpu}x: {n} frames, median {f[n // 2]:.1f} ms, p95 {p95:.1f} ms, "
                      f"over 33ms {janky} ({100 * janky / max(n, 1):.0f}%), worst {f[-1]:.0f} ms")
                page.close()
            b.close()
    finally:
        if srv:
            srv.shutdown()


if __name__ == "__main__":
    main(sys.argv[1:])
