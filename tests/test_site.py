#!/usr/bin/env python3
"""Browser tests for the rendered site (Playwright, Chromium).

  python3 tests/test_site.py               # run tests, write screenshots to tests/screenshots/
  python3 tests/test_site.py --no-shots    # tests only

Serves the repo root over a local HTTP server that behaves like GitHub Pages for unknown
paths (404.html with status 404). External requests are blocked and recorded: the page must
not make any. Exits non-zero on the first failing group, printing every failure.
"""

from __future__ import annotations

import functools
import http.server
import sys
import threading
from pathlib import Path

from playwright.sync_api import Page, sync_playwright

ROOT = Path(__file__).resolve().parent.parent
SHOTS = ROOT / "tests" / "screenshots"
WIDTHS = [320, 375, 390, 768, 1024, 1440, 1920, 2560, 3440]
SHOT_SIZES = {"mobile": (390, 844), "tablet": (768, 1024), "desktop": (1440, 900), "ultrawide": (3440, 1440)}
failures: list[str] = []


def check(cond: bool, msg: str) -> None:
    if not cond:
        failures.append(msg)
        print("FAIL", msg)


class Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send_error(self, code, message=None, explain=None):
        if code == 404:  # mimic GitHub Pages
            body = (ROOT / "404.html").read_bytes()
            self.send_response(404)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        super().send_error(code, message, explain)


def serve() -> tuple[http.server.ThreadingHTTPServer, str]:
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Handler, directory=str(ROOT)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{srv.server_address[1]}"


def settle(page: Page, timeout: int = 4000) -> None:
    """Wait until smooth scrolling has stopped (scrollY unchanged for ~150 ms)."""
    page.wait_for_function("""() => new Promise(r => { let y = scrollY, n = 0;
        const t = setInterval(() => { if (scrollY === y) { if (++n > 3) { clearInterval(t); r(true); } } else { y = scrollY; n = 0; } }, 50); })""",
        timeout=timeout)


def open_page(browser, base: str, w: int, h: int = 900, **kw) -> tuple[Page, list[str], list[str]]:
    ctx = browser.new_context(viewport={"width": w, "height": h}, **kw)
    page = ctx.new_page()
    errors: list[str] = []
    external: list[str] = []
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    page.on("pageerror", lambda e: errors.append(str(e)))

    def route(r):
        if r.request.url.startswith(base):
            r.continue_()
        else:
            external.append(r.request.url)
            r.abort()
    page.route("**/*", route)
    page.goto(base + "/", wait_until="networkidle")
    page.evaluate("document.fonts.ready")
    return page, errors, external


def test_viewports(browser, base: str) -> None:
    for w in WIDTHS:
        page, errors, external = open_page(browser, base, w)
        sw = page.evaluate("document.documentElement.scrollWidth")
        check(sw <= w, f"{w}px: horizontal overflow (scrollWidth {sw})")
        wide = page.evaluate("""() => [...document.querySelectorAll('body *')].filter(e => {
            const r = e.getBoundingClientRect(); return r.width && r.right > innerWidth + 1 && getComputedStyle(e).position !== 'fixed'
              && !e.closest('.visually-hidden, dialog, .menu-sheet, pre');
          }).slice(0, 5).map(e => e.tagName + '.' + e.className)""")
        check(not wide, f"{w}px: elements overflow the viewport: {wide}")
        check(not errors, f"{w}px: console errors: {errors}")
        check(not external, f"{w}px: external requests: {external}")
        imgs = page.evaluate("[...document.images].filter(i => i.loading !== 'lazy' && !(i.complete && i.naturalWidth)).map(i => i.src)")
        check(not imgs, f"{w}px: broken images {imgs}")
        small = page.evaluate("""() => [...document.querySelectorAll('a, button, input')].filter(e => {
            const r = e.getBoundingClientRect(); const s = getComputedStyle(e);
            return r.width && s.visibility !== 'hidden' && !e.closest('.prose, .visually-hidden, .footer, .entry, .dir-foot, .callout, dialog:not([open]), [hidden]')
              && (r.height < 24 || r.width < 24);
          }).map(e => (e.textContent || e.getAttribute('aria-label') || e.tagName).trim().slice(0, 30))""")
        check(not small, f"{w}px: touch targets under 24px: {small}")
        menu_visible = page.is_visible(".menu-btn")
        nav_visible = page.is_visible(".nav")
        check(menu_visible != nav_visible, f"{w}px: exactly one of nav / menu button should be visible")
        page.context.close()


def test_navigation(browser, base: str) -> None:
    page, errors, _ = open_page(browser, base, 1440)
    for sid in ("about", "projects", "setup", "contact"):
        page.click(f'.nav a[href="#{sid}"]')
        settle(page)
        cur = page.get_attribute(f'.nav a[href="#{sid}"]', "aria-current")
        check(cur == "true", f"nav: clicking {sid} does not mark it current")
        top = page.evaluate(f"document.getElementById('{sid}').getBoundingClientRect().top")
        at_end = page.evaluate("innerHeight + scrollY >= document.documentElement.scrollHeight - 2")
        check(-5 < top < 140 or (at_end and top < 900), f"nav: #{sid} not scrolled under the bar (top={top})")
    # every in-page anchor resolves
    bad = page.evaluate("[...document.querySelectorAll('a[href^=\"#\"]')].map(a => a.getAttribute('href')).filter(h => h.length > 1 && !document.getElementById(h.slice(1)))")
    check(not bad, f"nav: dangling anchors {bad}")
    # project links point at the personal GitHub account
    hrefs = page.eval_on_selector_all(".project .name, .entry-name", "els => els.map(e => e.href)")
    check(len(hrefs) >= 20, f"projects: expected 20+ project links, found {len(hrefs)}")
    check(all(h.startswith("https://github.com/r3dg0d/") for h in hrefs), "projects: link outside github.com/r3dg0d")
    page.context.close()


def test_mobile_menu(browser, base: str) -> None:
    page, errors, _ = open_page(browser, base, 375, 812, has_touch=True, is_mobile=True)
    btn = page.locator(".menu-btn")
    check(btn.get_attribute("aria-expanded") == "false", "menu: should start closed")
    btn.click()
    page.wait_for_timeout(300)
    check(btn.get_attribute("aria-expanded") == "true", "menu: aria-expanded not set on open")
    check(page.is_visible("#menu a[href='#setup']"), "menu: links not visible when open")
    focused = page.evaluate("document.activeElement.closest('#menu') !== null")
    check(focused, "menu: focus not moved into the menu")
    page.keyboard.press("Escape")
    page.wait_for_timeout(300)
    check(btn.get_attribute("aria-expanded") == "false", "menu: Escape does not close")
    check(page.evaluate("document.activeElement.classList.contains('menu-btn')"), "menu: focus not returned to button")
    btn.click()
    page.click("#menu a[href='#projects']")
    settle(page)
    check(page.get_attribute("#menu", "hidden") is not None, "menu: does not close after choosing a link")
    top = page.evaluate("document.getElementById('projects').getBoundingClientRect().top")
    check(-5 < top < 140, f"menu: did not navigate to #projects (top={top})")
    check(not errors, f"menu: console errors {errors}")
    page.context.close()


def test_filters(browser, base: str) -> None:
    page, errors, _ = open_page(browser, base, 1440)
    total = page.locator(".entry").count()
    visible = lambda: page.locator(".entry:visible").count()  # noqa: E731
    check(visible() == total, "filters: not all entries visible initially")
    page.click('.filter[data-filter="privacy"]')
    n = visible()
    expect = page.locator('.entry[data-cat="privacy"]').count()
    check(n == expect and 0 < n < total, f"filters: privacy shows {n}, expected {expect}")
    check(page.get_attribute('.filter[data-filter="privacy"]', "aria-pressed") == "true", "filters: aria-pressed not updated")
    check(str(n) in page.inner_text("#dir-count"), "filters: live count not updated")
    page.click('.filter[data-filter="all"]')
    page.fill("#dir-search", "rust")
    check(0 < visible() < total, "filters: text search does nothing")
    page.fill("#dir-search", "zzzznotathing")
    check(visible() == 0 and page.is_visible(".directory .empty"), "filters: empty state missing")
    page.fill("#dir-search", "")
    check(visible() == total, "filters: clearing search does not restore all")
    check(not errors, f"filters: console errors {errors}")
    page.context.close()


def test_palette(browser, base: str) -> None:
    page, errors, _ = open_page(browser, base, 1440)
    page.keyboard.press("Control+k")
    page.wait_for_timeout(250)
    check(page.evaluate("document.getElementById('palette').open"), "palette: Ctrl+K does not open")
    check(page.evaluate("document.activeElement.id") == "palette-q", "palette: input not focused")
    page.keyboard.type("blurcam")
    first = page.inner_text(".palette-item[aria-selected='true'] .t")
    check(first == "blurcam", f"palette: top result for 'blurcam' is {first!r}")
    page.keyboard.press("Escape")
    page.wait_for_timeout(200)
    check(not page.evaluate("document.getElementById('palette').open"), "palette: Escape does not close")
    page.keyboard.press("/")
    page.keyboard.type("setup")
    page.keyboard.press("Enter")
    settle(page)
    top = page.evaluate("document.getElementById('setup').getBoundingClientRect().top")
    check(-5 < top < 140, f"palette: Enter on 'setup' did not jump (top={top})")
    page.keyboard.press("Control+k")
    page.keyboard.press("ArrowDown")
    page.keyboard.press("ArrowDown")
    sel = page.get_attribute("#palette-q", "aria-activedescendant")
    check(sel == "pi-2", f"palette: arrow keys move selection (got {sel})")
    page.keyboard.press("Escape")
    check(not errors, f"palette: console errors {errors}")
    page.context.close()


def test_keyboard(browser, base: str) -> None:
    page, errors, _ = open_page(browser, base, 1440)
    page.keyboard.press("Tab")
    page.wait_for_timeout(300)
    check(page.evaluate("document.activeElement.classList.contains('skip')"), "keyboard: first Tab is not the skip link")
    check(page.evaluate("document.activeElement.getBoundingClientRect().top >= 0"), "keyboard: skip link not visible on focus")
    # every focusable element gets a visible outline
    missing = []
    for _ in range(40):
        page.keyboard.press("Tab")
        info = page.evaluate("""() => { const e = document.activeElement; const s = getComputedStyle(e);
            const card = e.closest('.project, .link-card'); const cs = card && getComputedStyle(card);
            return {t: (e.textContent||e.getAttribute('aria-label')||'').trim().slice(0,30),
                    ok: (s.outlineStyle !== 'none' && parseFloat(s.outlineWidth) > 0) || (cs && cs.outlineStyle !== 'none' && parseFloat(cs.outlineWidth) > 0) || e.matches('input')}; }""")
        if not info["ok"]:
            missing.append(info["t"])
    check(not missing, f"keyboard: no visible focus on {missing[:5]}")
    page.context.close()


def test_lightbox_and_copy(browser, base: str) -> None:
    page, errors, _ = open_page(browser, base, 1440, permissions=["clipboard-read", "clipboard-write"])
    page.click(".shot")
    page.wait_for_timeout(400)
    check(page.evaluate("document.getElementById('lightbox').open"), "lightbox: does not open")
    check(page.evaluate("document.querySelector('#lightbox img').naturalWidth") == 1600, "lightbox: image not loaded")
    page.keyboard.press("Escape")
    page.click('.swatch[data-copy="#75a8dc"]')
    page.wait_for_timeout(100)
    check(page.evaluate("navigator.clipboard.readText()") == "#75a8dc", "copy: swatch did not copy")
    check("#75a8dc" in page.inner_text(".toast"), "copy: no confirmation toast")
    check(not errors, f"lightbox/copy: console errors {errors}")
    page.context.close()


def test_no_js(browser, base: str) -> None:
    page, errors, external = open_page(browser, base, 1024, java_script_enabled=False)
    n = page.locator(".entry:visible").count()
    check(n == page.locator(".entry").count() and n > 0, "no-js: directory entries hidden")
    check(page.locator(".project:visible").count() == 6, "no-js: featured projects hidden")
    op = page.evaluate("getComputedStyle(document.querySelector('.welcome')).opacity")
    check(op == "1", "no-js: hero is invisible")
    page.context.close()


def test_reduced_motion(browser, base: str) -> None:
    page, errors, _ = open_page(browser, base, 1440, reduced_motion="reduce")
    op = page.evaluate("[...document.querySelectorAll('.project')].map(e => getComputedStyle(e).opacity)")
    check(all(o == "1" for o in op), "reduced-motion: cards hidden until scroll")
    dur = page.evaluate("getComputedStyle(document.querySelector('.project')).transitionDuration")
    check(all(float(d.rstrip("s")) < 0.02 for d in dur.split(",")), f"reduced-motion: transitions still run ({dur})")
    page.context.close()


def test_404(browser, base: str) -> None:
    ctx = browser.new_context(viewport={"width": 390, "height": 844})
    page = ctx.new_page()
    resp = page.goto(base + "/no/such/page")
    check(resp.status == 404, f"404: status {resp.status}")
    check("Nothing on this workspace" in page.inner_text("h1"), "404: custom page not served")
    check(page.evaluate("getComputedStyle(document.body).fontFamily").startswith('"Google Sans Flex"'), "404: stylesheet not applied at a nested path")
    ctx.close()


def test_axe(browser, base: str) -> None:
    """WCAG 2.2 AA via axe-core when it is available locally (never fetched from a CDN at test time)."""
    axe = next((p for p in [ROOT / "node_modules/axe-core/axe.min.js", Path("/tmp/axe.min.js")] if p.is_file()), None)
    if not axe:
        print("skip axe: axe-core not found (npm i axe-core, or put axe.min.js in /tmp)")
        return
    for w in (390, 1440):
        page, _, _ = open_page(browser, base, w, reduced_motion="reduce")
        page.add_script_tag(path=str(axe))
        res = page.evaluate("axe.run(document, {runOnly: ['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa','best-practice']})")
        for v in res["violations"]:
            nodes = [n["target"] for n in v["nodes"][:3]]
            check(False, f"axe {w}px: {v['id']} ({v['impact']}): {v['help']} {nodes}")
        print(f"axe {w}px: {len(res['violations'])} violations, {len(res['passes'])} rules passed")
        page.context.close()


def screenshots(browser, base: str) -> None:
    SHOTS.mkdir(exist_ok=True)
    for name, (w, h) in SHOT_SIZES.items():
        page, _, _ = open_page(browser, base, w, h, reduced_motion="reduce")
        page.evaluate("Promise.all([...document.images].map(i => { i.loading = 'eager'; return i.decode().catch(() => {}); }))")
        page.screenshot(path=str(SHOTS / f"{name}.png"))
        page.screenshot(path=str(SHOTS / f"{name}-full.png"), full_page=True)
        page.context.close()


def main(argv: list[str]) -> int:
    srv, base = serve()
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            for t in (test_viewports, test_navigation, test_mobile_menu, test_filters, test_palette, test_keyboard,
                      test_lightbox_and_copy, test_no_js, test_reduced_motion, test_404, test_axe):
                before = len(failures)
                t(browser, base)
                print(("ok  " if len(failures) == before else "FAIL") + " " + t.__name__)
            if "--no-shots" not in argv:
                screenshots(browser, base)
                print(f"screenshots in {SHOTS.relative_to(ROOT)}/")
            browser.close()
    finally:
        srv.shutdown()
    print(f"\n{len(failures)} failure(s)")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
