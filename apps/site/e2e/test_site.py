"""End-to-end checks of the built landing page, in a real browser (Chromium unless E2E_BROWSER says otherwise).

Serves dist/ on a free local port and drives it with Playwright. Build first (`pnpm build`);
`pnpm test:e2e` does both. Needs `pip install playwright && playwright install chromium`.
E2E_BROWSER=firefox or webkit runs the same checks there (install that browser the same way).
"""

import functools
import gzip
import http.server
import json
import os
import re
import threading
import unittest
from contextlib import contextmanager
from pathlib import Path

try:
    from playwright.sync_api import sync_playwright
except ImportError:  # pragma: no cover - reported as a skip, CI installs it
    sync_playwright = None

SITE = Path(__file__).resolve().parent.parent
DIST = SITE / "dist"
STATS = json.loads((SITE / "src" / "stats.json").read_text(encoding="utf-8"))
PACKAGE = json.loads((SITE.parent / "create-ai-os" / "package.json").read_text(encoding="utf-8"))["name"]
COMMAND = f"npx {PACKAGE}"
DESKTOP = {"width": 1280, "height": 800}
PHONE = {"width": 375, "height": 812}
FACT_KEYS = ("skills_linked", "agents", "mcp_enabled", "brew_total", "pip_packages")
BROWSER = os.environ.get("E2E_BROWSER", "chromium")
# Only Chromium lets a test grant clipboard access; elsewhere the "Copied" message is the evidence.
CLIPBOARD = {"permissions": ["clipboard-read", "clipboard-write"]} if BROWSER == "chromium" else {}
FIRST_LOAD_GZIP_BUDGET = 150_000  # bytes, entry JS + CSS from dist/index.html


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


@unittest.skipIf(sync_playwright is None, "playwright is not installed")
@unittest.skipUnless((DIST / "index.html").is_file(), "run `pnpm build` first: dist/ is missing")
class SiteE2E(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        handler = functools.partial(QuietHandler, directory=str(DIST))
        cls.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.url = f"http://127.0.0.1:{cls.server.server_address[1]}/"
        cls.pw = sync_playwright().start()
        cls.browser = getattr(cls.pw, BROWSER).launch()

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()
        cls.server.shutdown()
        cls.server.server_close()

    @contextmanager
    def visit(self, viewport=DESKTOP, **context_options):
        context = self.browser.new_context(viewport=viewport, **context_options)
        page = context.new_page()
        problems = []
        page.on("console", lambda m: problems.append(f"console.{m.type}: {m.text}") if m.type in ("error", "warning") else None)
        page.on("pageerror", lambda e: problems.append(f"pageerror: {e}"))
        page.on("requestfailed", lambda r: problems.append(f"request failed: {r.url}"))
        page.on("response", lambda r: problems.append(f"HTTP {r.status}: {r.url}") if r.status >= 400 else None)
        page.goto(self.url, wait_until="networkidle")
        try:
            yield page
            self.assertEqual(problems, [], "the page logged errors, warnings or failed requests")
        finally:
            context.close()

    def test_loads_cleanly_with_the_page_identity(self):
        with self.visit() as page:
            self.assertIn("AI-OS", page.title())
            self.assertEqual(page.locator("h1").count(), 1)
            self.assertIn("operating system", page.locator("h1").inner_text())
            self.assertEqual(page.locator("main").count(), 1)

    def test_header_stays_on_screen_and_install_is_one_click_away(self):
        with self.visit() as page:
            page.mouse.wheel(0, 2000)
            page.wait_for_function("scrollY > 1500")
            self.assertEqual(page.eval_on_selector("header", "e => e.getBoundingClientRect().top"), 0)
            page.locator("header").get_by_text("Install", exact=True).click()
            page.wait_for_function("location.hash === '#install'")
            page.wait_for_function(
                "() => { const r = document.getElementById('install').getBoundingClientRect(); return r.top < innerHeight && r.bottom > 0 }"
            )

    def test_facts_are_above_the_fold_on_a_laptop(self):
        with self.visit() as page:
            self.assertLess(page.eval_on_selector("#facts", "e => e.getBoundingClientRect().top"), DESKTOP["height"])

    def test_skip_link_moves_focus_to_main(self):
        with self.visit() as page:
            # Safari reaches links with Option+Tab unless the user changes its settings.
            page.keyboard.press("Alt+Tab" if BROWSER == "webkit" else "Tab")
            self.assertEqual(page.evaluate("document.activeElement.textContent"), "Skip to content")
            page.keyboard.press("Enter")
            self.assertEqual(page.evaluate("document.activeElement.id"), "main")

    def test_the_focused_install_panel_shows_a_focus_ring(self):
        with self.visit() as page:
            page.get_by_role("tab").nth(0).focus()
            page.keyboard.press("Tab")
            self.assertEqual(page.evaluate("document.activeElement.getAttribute('data-slot')"), "tabs-content")
            self.assertNotEqual(page.evaluate("getComputedStyle(document.activeElement).boxShadow"), "none")

    def test_hero_chips_and_fact_labels_each_stay_on_one_line(self):
        for width in (1024, 1280, 1440, 1920):
            with self.visit(viewport={"width": width, "height": 900}) as page:
                chips = page.eval_on_selector_all("#top h1 ~ div:last-of-type > *", "els => new Set(els.map(e => Math.round(e.getBoundingClientRect().top))).size")
                self.assertEqual(chips, 1, f"{width}: the chips wrap")
                if width >= 1280:
                    labels = page.eval_on_selector_all("#facts li > div:last-child", "els => els.map(e => Math.round(e.getBoundingClientRect().height))")
                    self.assertEqual(len(set(labels)), 1, f"{width}: a fact label wraps: {labels}")

    def test_hero_grid_spans_the_whole_window_on_wide_screens(self):
        with self.visit(viewport={"width": 1920, "height": 1080}) as page:
            box = page.eval_on_selector(".hero-grid", "e => { const r = e.getBoundingClientRect(); return [r.left, r.right] }")
            self.assertEqual(box, [0, 1920])
            self.assertEqual(page.eval_on_selector("h1", "e => e.getBoundingClientRect().left"), 352)

    OPACITIES = "() => [...document.querySelectorAll('.reveal')].map(e => Number(getComputedStyle(e).opacity))"

    def test_every_section_aligns_with_the_header_and_its_hairline_spans_the_window(self):
        for width in (1280, 1920):
            with self.visit(viewport={"width": width, "height": 1080}) as page:
                logo = page.eval_on_selector("header a", "e => e.getBoundingClientRect().left")
                lefts = page.eval_on_selector_all("main h2", "els => els.map(e => Math.round(e.getBoundingClientRect().left))")
                self.assertEqual(len(lefts), 7)
                self.assertEqual(set(lefts), {round(logo)}, f"{width}: h2 left edges {lefts}, logo {logo}")
                lines = page.eval_on_selector_all("main > section:not(#top), footer", "els => els.map(e => { const r = e.getBoundingClientRect(); return [r.left, r.right] })")
                self.assertTrue(all(line == [0, width] for line in lines), lines)

    def test_sections_come_in_the_story_order(self):
        with self.visit() as page:
            ids = page.eval_on_selector_all("main > section", "els => els.map(e => e.id)")
            self.assertEqual(ids, ["top", "what", "how", "upkeep", "method", "proof", "install", ""])

    def test_how_it_works_is_compact(self):
        with self.visit() as page:
            self.assertLess(page.eval_on_selector("#how", "e => e.getBoundingClientRect().height"), 1150)

    def test_a_section_scrolled_into_view_is_fully_visible(self):
        with self.visit() as page:
            self.assertEqual(page.eval_on_selector_all(".reveal", "els => els.length"), 6)
            # a section far below starts hidden: the reveal really runs, and is scroll-linked
            self.assertEqual(page.evaluate("Number(getComputedStyle(document.querySelector('#install .reveal')).opacity)"), 0)
            page.evaluate("document.querySelector('#install .reveal').scrollIntoView({block: 'center'})")
            page.wait_for_function("Number(getComputedStyle(document.querySelector('#install .reveal')).opacity) === 1")
            for section in ("what", "how", "upkeep", "method", "proof"):
                page.evaluate(f"document.querySelector('#{section} .reveal').scrollIntoView({{block: 'center'}})")
                page.wait_for_function(f"Number(getComputedStyle(document.querySelector('#{section} .reveal')).opacity) === 1")
            # headings never animate
            self.assertEqual(page.eval_on_selector_all("main h2", "els => els.map(e => getComputedStyle(e).opacity)"), ["1"] * 7)

    def test_reduced_motion_shows_every_section_before_any_scrolling(self):
        with self.visit(reduced_motion="reduce") as page:
            self.assertEqual(page.evaluate(self.OPACITIES), [1] * 6)
            self.assertEqual(page.eval_on_selector_all(".reveal", "els => els.map(e => getComputedStyle(e).animationName)"), ["none"] * 6)

    def test_without_scroll_timelines_nothing_is_hidden(self):
        # Chromium supports them, so simulate an older browser: the stylesheet loses the property, `@supports` fails
        context = self.browser.new_context(viewport=DESKTOP)
        context.route("**/*.css", lambda route: route.fulfill(response=route.fetch(), body=route.fetch().text().replace("animation-timeline", "x-animation-timeline")))
        try:
            page = context.new_page()
            page.goto(self.url, wait_until="networkidle")
            self.assertEqual(page.evaluate("CSS.supports('animation-timeline: view()')"), True)
            self.assertEqual(page.evaluate(self.OPACITIES), [1] * 6)
            self.assertEqual(page.eval_on_selector("header", "e => getComputedStyle(e).borderBottomColor"), "rgb(43, 45, 56)")
        finally:
            context.close()

    def test_the_heading_font_is_preloaded_once_and_only_two_fonts_are_fetched(self):
        html = (DIST / "index.html").read_text(encoding="utf-8")
        tags = re.findall(r'<link rel="preload"[^>]*>', html)
        self.assertEqual(len(tags), 1, tags)
        self.assertIn('as="font"', tags[0])
        self.assertIn("crossorigin", tags[0])
        href = re.search(r'href="/(assets/space-grotesk-latin-wght-normal-[^"]+\.woff2)"', tags[0])
        self.assertTrue(href and (DIST / href.group(1)).is_file(), tags[0])
        with self.visit() as page:
            fonts = page.evaluate("performance.getEntriesByType('resource').filter(e => e.name.endsWith('.woff2')).map(e => e.name.split('/').pop())")
            self.assertEqual(len(fonts), 2, fonts)
            self.assertEqual(len(set(fonts)), 2, f"a font was downloaded twice: {fonts}")
            self.assertIn(href.group(1).split("/")[-1], fonts)

    def test_header_hairline_does_not_animate_under_reduced_motion(self):
        with self.visit(reduced_motion="reduce") as page:
            self.assertEqual(page.eval_on_selector("header", "e => getComputedStyle(e).animationName"), "none")
            self.assertEqual(page.eval_on_selector("header", "e => getComputedStyle(e).borderBottomColor"), "rgb(43, 45, 56)")

    def test_wide_bento_cards_are_filled_from_lg_and_the_extras_stay_inside_their_card(self):
        with self.visit(viewport={"width": 1280, "height": 800}) as page:
            boxes = page.evaluate("""() => [[0, 'div.lg\\\\:flex[aria-hidden=true]'], [3, 'pre[aria-hidden=true]']].map(([i, selector]) => {
                const card = document.querySelectorAll('#what .group')[i];
                const c = card.getBoundingClientRect();
                const extra = card.querySelector(selector).getBoundingClientRect();
                const hit = r => !(extra.right < r.left || extra.left > r.right || extra.bottom < r.top || extra.top > r.bottom);
                return {inside: extra.left >= c.left && extra.right <= c.right && extra.top >= c.top && extra.bottom <= c.bottom,
                        overlaps: ['h3', 'p', 'svg'].map(tag => { const range = document.createRange(); range.selectNodeContents(card.querySelector(tag)); return hit(range.getBoundingClientRect()) })};
            })""")
            for box in boxes:
                self.assertTrue(box["inside"], boxes)
                self.assertEqual(box["overlaps"], [False, False, False], boxes)
        with self.visit(viewport={"width": 375, "height": 800}) as page:
            shown = page.eval_on_selector_all("#what .group div.lg\\:flex, #what .group pre", "els => els.filter(e => getComputedStyle(e).display !== 'none').length")
            self.assertEqual(shown, 0)

    def test_install_panel_copy_button_copies_the_command_and_the_installer_screens_load(self):
        with self.visit(**CLIPBOARD) as page:
            page.get_by_role("button", name="Copy the install command").click()
            page.wait_for_function("document.querySelector('#install button[aria-label] [aria-live=polite]').textContent === 'Copied'")
            if CLIPBOARD:
                self.assertEqual(page.evaluate("navigator.clipboard.readText()"), COMMAND)
            page.evaluate("document.querySelector('#install figure').scrollIntoView()")
            page.wait_for_function("[...document.querySelectorAll('#install figure img')].every(i => i.complete && i.naturalWidth > 0)")
            self.assertEqual(page.eval_on_selector_all("#install figure img", "els => els.map(i => [i.naturalWidth, i.naturalHeight])"), [[1200, 984]] * 2)
            self.assertEqual(page.eval_on_selector("#install", "e => e.querySelectorAll('pre').length"), 1)

    def test_install_tabs_are_a_full_touch_target_and_the_panel_ring_hugs_the_block(self):
        with self.visit() as page:
            self.assertGreaterEqual(page.eval_on_selector("[role=tab]", "e => e.getBoundingClientRect().height"), 44)
            page.get_by_role("tab").nth(0).focus()
            page.keyboard.press("Tab")
            box = page.evaluate("""() => { const p = document.activeElement.getBoundingClientRect(), b = document.querySelector('#install pre').getBoundingClientRect();
                return [Math.abs(p.left - b.left), Math.abs(p.right - b.right), Math.abs(p.top - b.top), Math.abs(p.bottom - b.bottom)] }""")
            self.assertEqual(box, [0, 0, 0, 0])
            self.assertNotEqual(page.evaluate("getComputedStyle(document.activeElement).boxShadow"), "none")

    def test_footer_links_are_44px_targets_and_the_plansmith_corner_is_visible(self):
        with self.visit() as page:
            heights = page.eval_on_selector_all("footer a", "els => els.map(e => Math.round(e.getBoundingClientRect().height))")
            self.assertEqual(len(heights), 4)
            self.assertTrue(all(h >= 44 for h in heights), heights)
            self.assertGreaterEqual(page.eval_on_selector("footer a[href*=npmjs]", "e => e.getBoundingClientRect().width"), 38)
            page.locator("#proof img").scroll_into_view_if_needed()
            page.wait_for_function("document.querySelector('#proof img').complete")
            self.assertEqual(page.eval_on_selector("#proof img", "e => getComputedStyle(e).objectPosition"), "0% 0%")
            self.assertGreaterEqual(page.eval_on_selector("#proof a[target=_blank]", "e => e.getBoundingClientRect().height"), 44)

    def test_header_buttons_and_bento_links_are_44px_touch_targets_on_a_phone(self):
        with self.visit(viewport=PHONE) as page:
            heights = page.eval_on_selector_all("header .flex.items-center.gap-2 a", "els => els.map(e => Math.round(e.getBoundingClientRect().height))")
            self.assertEqual(len(heights), 2)
            self.assertTrue(all(h >= 44 for h in heights), heights)
            links = page.evaluate("""() => [...document.querySelectorAll('#what .group')].map(card => {
                const a = card.querySelector('a[href]:not([aria-hidden])'), r = a.getBoundingClientRect(), c = card.getBoundingClientRect();
                return {h: Math.round(r.height), display: getComputedStyle(a.closest('div.pointer-events-none')).display, insideCard: r.top >= c.top && r.bottom <= c.bottom} })""")
            visible = [l for l in links if l["display"] != "none"]
            self.assertEqual(len(visible), 4, links)
            for l in visible:
                self.assertGreaterEqual(l["h"], 44, links)
                self.assertTrue(l["insideCard"], links)

    def test_llms_txt_is_served_as_text_and_the_social_card_is_the_right_size(self):
        import urllib.request
        with urllib.request.urlopen(self.url + "llms.txt") as response:
            self.assertTrue(response.headers["Content-Type"].startswith("text/plain"))
            body = response.read().decode("utf-8")
        self.assertTrue(body.startswith("# AI-OS"))
        self.assertIn(COMMAND, body)
        self.assertNotRegex(body, r"\d{3} skills")
        og = (DIST / "og.png").read_bytes()
        self.assertEqual(og[:8], b"\x89PNG\r\n\x1a\n")
        self.assertEqual((int.from_bytes(og[16:20], "big"), int.from_bytes(og[20:24], "big")), (1200, 630))
        self.assertLessEqual(len(og), 200_000)

    def test_the_diagram_beams_rest_while_the_page_is_at_the_top(self):
        with self.visit() as page:
            page.wait_for_timeout(1500)
            beams = "[...document.querySelectorAll('#how svg path[stroke-dasharray]')].map(e => getComputedStyle(e).strokeDashoffset)"
            before = page.evaluate(beams)
            page.wait_for_timeout(1500)
            self.assertEqual(len(before), 9)
            self.assertEqual(page.evaluate(beams), before, "beams keep animating while off screen")
            page.evaluate("document.querySelector('#how').scrollIntoView({block: 'center'})")
            page.wait_for_timeout(1200)
            self.assertNotEqual(page.evaluate(beams), before, "beams do not run when the diagram is on screen")

    def test_hero_quotes_the_published_numbers(self):
        with self.visit() as page:
            hero = page.locator("#top").inner_text()
            self.assertIn(f"{STATS['skills_linked']} skills and {STATS['mcp_enabled']} MCP servers", hero)

    def test_in_page_anchors_resolve_and_scroll_to_their_target(self):
        with self.visit() as page:
            hrefs = page.eval_on_selector_all("a[href^='#']", "els => els.map(e => e.getAttribute('href'))")
            self.assertIn("#install", hrefs)
            for href in hrefs:
                self.assertEqual(page.locator(href).count(), 1, href)
            page.get_by_role("link", name="See what it installs").click()
            page.wait_for_function("location.hash === '#install'")
            page.wait_for_function(
                "() => { const r = document.getElementById('install').getBoundingClientRect(); return r.top < innerHeight && r.bottom > 0 }"
            )

    def test_copy_button_puts_the_command_on_the_clipboard(self):
        with self.visit(**CLIPBOARD) as page:
            # The closing section has a copy control too: this is the hero's
            button = page.locator("#top").get_by_role("button", name=COMMAND)
            button.click()
            page.wait_for_function("document.querySelector('[aria-live=polite]').textContent === 'Copied'")
            if CLIPBOARD:
                self.assertEqual(page.evaluate("navigator.clipboard.readText()"), COMMAND)
            page.wait_for_function("document.querySelector('[aria-live=polite]').textContent === ''", timeout=5000)

    @staticmethod
    def install_panel(page):
        # The previous panel can linger while its exit animation runs; wait until only one is left.
        page.wait_for_function("document.querySelectorAll('#install pre').length === 1")
        return page.locator("#install pre").inner_text()

    def test_install_tabs_switch_by_mouse_and_keyboard(self):
        with self.visit() as page:
            tabs = page.get_by_role("tab")
            self.assertEqual(tabs.all_inner_texts(), ["macOS", "Windows", "Linux"])
            self.assertEqual(tabs.nth(0).get_attribute("aria-selected"), "true")
            tabs.nth(1).click()
            self.assertIn("powershell -ExecutionPolicy Bypass", self.install_panel(page))
            tabs.nth(0).focus()
            page.keyboard.press("ArrowRight")
            self.assertEqual(tabs.nth(1).get_attribute("aria-selected"), "true")
            tabs.nth(1).click()
            tabs.nth(2).click()
            self.assertIn("Homebrew on Linux", self.install_panel(page))
            for index in range(3):
                tabs.nth(index).click()
                self.assertIn(COMMAND, self.install_panel(page))

    def test_hero_demo_types_the_command_and_ends_ready(self):
        with self.visit() as page:
            demo = page.locator("#top figure")
            self.assertIn(f"{STATS['skills_linked']} skills", demo.get_attribute("aria-label"))
            page.wait_for_function(
                "text => document.querySelector('#top figure .ss-term__cmd')?.textContent === text", arg=COMMAND, timeout=8000
            )
            page.wait_for_function(
                "() => document.querySelector('#top figure .ai-badge')?.dataset.tone === 'success'", timeout=12000
            )
            self.assertIn(str(STATS["skills_linked"]), demo.inner_text())

    def test_facts_count_up_to_the_published_values(self):
        with self.visit() as page:
            page.locator("#facts").scroll_into_view_if_needed()
            expected = [f"{STATS[key]:,}" for key in FACT_KEYS]
            page.wait_for_function(
                "expected => [...document.querySelectorAll('#facts li [aria-hidden=true]')].map(e => e.textContent).join() === expected.join()",
                arg=expected,
                timeout=8000,
            )

    def test_reduced_motion_shows_final_values_without_counting(self):
        with self.visit(reduced_motion="reduce") as page:
            page.locator("#facts").scroll_into_view_if_needed()
            page.wait_for_timeout(300)
            shown = page.eval_on_selector_all("#facts li [aria-hidden=true]", "els => els.map(e => e.textContent)")
            self.assertEqual(shown, [f"{STATS[key]:,}" for key in FACT_KEYS])

    def test_screenshot_image_loads_with_its_intrinsic_size(self):
        with self.visit() as page:
            image = page.locator("img[alt^='Plansmith']")
            image.scroll_into_view_if_needed()
            page.wait_for_function("document.querySelector(\"img[alt^='Plansmith']\").complete")
            natural = image.evaluate("img => [img.naturalWidth, img.naturalHeight]")
            self.assertEqual(natural, [1200, 630])

    def test_no_horizontal_scroll_on_phone_or_desktop(self):
        for viewport in (PHONE, DESKTOP):
            with self.visit(viewport=viewport) as page:
                overflow = page.evaluate("document.documentElement.scrollWidth - innerWidth")
                self.assertLessEqual(overflow, 0, f"{viewport}: page is {overflow}px wider than the viewport")

    def test_every_heading_is_visible_text_in_reading_order(self):
        with self.visit() as page:
            levels = page.eval_on_selector_all("h1, h2, h3", "els => els.map(e => Number(e.tagName[1]))")
            self.assertEqual(levels[0], 1)
            self.assertTrue(all(b - a <= 1 for a, b in zip(levels, levels[1:])), f"heading levels skip a step: {levels}")

    def test_first_load_js_and_css_stay_within_the_gzip_budget(self):
        # From the bundle-optimizer audit (2026-11-14): 158.7 kB before LazyMotion, about 145 kB after. Lower the
        # budget when the page gets lighter; raise it only with a reason in the commit.
        html = (DIST / "index.html").read_text(encoding="utf-8")
        files = re.findall(r'(?:src|href)="/?(assets/[^"]+\.(?:js|css))"', html)
        self.assertTrue(files, "no entry JS/CSS found in dist/index.html")
        total = sum(len(gzip.compress((DIST / f).read_bytes(), 9)) for f in files)
        self.assertLessEqual(total, FIRST_LOAD_GZIP_BUDGET, f"first-load JS+CSS is {total} bytes gzip: {files}")

    def test_core_web_vitals_and_no_long_tasks_after_load(self):
        # Lab numbers on a local unthrottled build: a regression alarm, not field data (perf-auditor does that).
        context = self.browser.new_context(viewport=DESKTOP)
        page = context.new_page()
        page.add_init_script("""
            window.__v = {lcp: 0, cls: 0, long: []};
            new PerformanceObserver(l => l.getEntries().forEach(e => window.__v.lcp = e.startTime))
                .observe({type: 'largest-contentful-paint', buffered: true});
            new PerformanceObserver(l => l.getEntries().forEach(e => { if (!e.hadRecentInput) window.__v.cls += e.value }))
                .observe({type: 'layout-shift', buffered: true});
            new PerformanceObserver(l => l.getEntries().forEach(e => window.__v.long.push([e.startTime, e.duration])))
                .observe({type: 'longtask', buffered: true});
        """)
        try:
            page.goto(self.url, wait_until="networkidle")
            page.mouse.wheel(0, 4000)
            page.wait_for_timeout(1500)
            v = page.evaluate("window.__v")
            self.assertLess(v["lcp"], 2500, f"LCP {v['lcp']:.0f} ms")
            self.assertLess(v["cls"], 0.1, f"CLS {v['cls']:.3f}")
            after_load = [d for start, d in v["long"] if start > v["lcp"] and d > 200]
            self.assertEqual(after_load, [], f"main-thread tasks over 200 ms after LCP: {after_load}")
        finally:
            context.close()

    def test_repeated_reloads_do_not_grow_the_dom_or_log_errors(self):
        # A small stability check (stability-tester goes further): ten reloads, same DOM size, no errors.
        with self.visit() as page:
            sizes = []
            for _ in range(10):
                page.reload(wait_until="networkidle")
                sizes.append(page.evaluate("document.getElementsByTagName('*').length"))
            self.assertLessEqual(max(sizes) - min(sizes), 5, f"DOM size drifts across reloads: {sizes}")


if __name__ == "__main__":
    unittest.main()
