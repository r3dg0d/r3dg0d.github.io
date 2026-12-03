#!/usr/bin/env python3
"""Render og-image.png and the PNG icons from their HTML/SVG sources with Playwright.

  python3 scripts/render_assets.py

Needs the Python Playwright package and a Chromium it can launch
(on NixOS: nix-shell -p python3Packages.playwright, with
PLAYWRIGHT_BROWSERS_PATH=$(nix build --print-out-paths nixpkgs#playwright-driver.browsers)).
The repo is served over a throwaway local HTTP server so the page loads the site's own fonts.
"""

from __future__ import annotations

import functools
import http.server
import threading
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
MARK = (ROOT / "favicon.svg").read_text(encoding="utf-8")


def serve() -> tuple[http.server.ThreadingHTTPServer, str]:
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *args):
            pass

    handler = functools.partial(Quiet, directory=str(ROOT))
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{srv.server_address[1]}"


def icon_html(size: int, full_bleed: bool) -> str:
    svg = MARK.replace("<svg ", f'<svg width="{size}" height="{size}" ', 1)
    if full_bleed:  # iOS masks the corners itself; give it a square tile
        svg = svg.replace('rx="9"', 'rx="0"', 1)
    return (f"<!doctype html><html><body style='margin:0;background:transparent'>{svg}</body></html>")


def main() -> None:
    srv, base = serve()
    try:
        with sync_playwright() as p:
            b = p.chromium.launch()
            page = b.new_page(viewport={"width": 1200, "height": 630})
            page.goto(f"{base}/scripts/og-image.html")
            page.evaluate("document.fonts.ready")
            page.screenshot(path=str(ROOT / "og-image.png"))
            for name, size, bleed in (("favicon.png", 64, False), ("apple-touch-icon.png", 180, True), ("icon-512.png", 512, False)):
                pg = b.new_page(viewport={"width": size, "height": size})
                pg.set_content(icon_html(size, bleed))
                pg.screenshot(path=str(ROOT / name), omit_background=True)
                pg.close()
            b.close()
    finally:
        srv.shutdown()
    print("rendered og-image.png, favicon.png, apple-touch-icon.png, icon-512.png")


if __name__ == "__main__":
    main()
