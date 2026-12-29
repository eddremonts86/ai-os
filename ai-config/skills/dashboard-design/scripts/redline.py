#!/usr/bin/env python3
"""redline: measure a rendered dashboard and draw its layout maths on a screenshot.

  redline.py URL_OR_FILE [--out DIR] [--width 1440] [--height 1066] [--card CSS] [--main CSS] [--wait MS]
             [--screens 2] [--storage-state FILE]

Writes DIR/redline-WIDTH.png (gaps orange, boxes blue, like a design hand-off), DIR/clean-WIDTH.png and
DIR/grey-WIDTH.png, prints the numbers, and fails on what a person sees as "slightly off" without being able to say why:
  - rows of cards that do not start and end on the same two edges
  - more than one gap size between cards
  - cards in one row with different heights
  - no single biggest number (the hero metric), or it is under 1.25x the next number
  - more than 3 card/control radii, more than 4 control heights, more than 7 font sizes
  - text drawn over other text or past the edge of its card, and horizontal overflow of the page
  - on a desktop width, cards that go on past --screens screens (2; use 1 for a page that is watched)
It prints CHECK, without failing, for list rows, table rows and cards that hold no link or button.

Cards are the outermost matches of --card inside --main. Mark them with data-card (or shadcn's
data-slot="card") when the markup has neither. Exit 0 PASS, 1 FAIL, 2 could not run.

It proves the arithmetic, not the design: right metric, right order and right words are still yours to judge.
Needs Playwright with Chromium or Chrome: run with ~/.ai-os/venv/bin/python.
"""

import argparse
import sys
from pathlib import Path
from urllib.parse import urlparse

MEASURE_JS = r"""([cardSel, mainSel]) => {
  const vis = e => { const r = e.getBoundingClientRect(), s = getComputedStyle(e);
    return r.width > 1 && r.height > 1 && s.visibility !== 'hidden' && s.opacity !== '0'; };
  const box = e => { const r = e.getBoundingClientRect();
    return {x: r.left + scrollX, y: r.top + scrollY, w: r.width, h: r.height}; };
  const main = document.querySelector(mainSel) || document.body;
  const all = [...main.querySelectorAll(cardSel)].filter(vis);
  const cards = all.filter(e => !all.some(o => o !== e && o.contains(e)));
  const name = e => (e.getAttribute('aria-label') || e.querySelector('h1,h2,h3,h4,[data-slot="card-title"]')?.textContent
    || e.textContent || '').trim().replace(/\s+/g, ' ').slice(0, 28);
  // A link counts as a control when it is drawn like a button (fill or border), outside the navigation.
  const drawn = e => { const s = getComputedStyle(e);
    return s.display !== 'inline' && (parseFloat(s.borderTopWidth) > 0 || !/^(transparent|rgba\(.*, 0\))$/.test(s.backgroundColor)); };
  // Only the page's own: the shell around it (sidebar, top bar) is shared and not this page's to fix.
  const controls = [...main.querySelectorAll('button, [role="button"], input:not([type=checkbox]):not([type=radio]):not([type=hidden]), select')]
    .concat([...main.querySelectorAll('a[href]')].filter(e => !e.closest('nav') && !e.matches(cardSel) && drawn(e))).filter(vis);
  const texts = [], walk = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  while (walk.nextNode()) { const e = walk.currentNode.parentElement, t = walk.currentNode.textContent.trim();
    if (t && e && !e.closest('script,style,svg,noscript') && vis(e))
      texts.push({t: t.slice(0, 28), size: parseFloat(getComputedStyle(e).fontSize), main: main.contains(e), ...box(e)}); }
  const radius = e => parseFloat(getComputedStyle(e).borderTopLeftRadius) || 0;
  // Rows and cards with nothing to open or press. Some are right as they are, so a person judges the list.
  const inert = e => vis(e) && !e.closest('a, button') && !e.querySelector('a[href], button, [role="button"], input, select');
  return {
    inert: [...cards.filter(inert), ...cards.filter(c => !inert(c)).flatMap(c => [...c.querySelectorAll('li, tbody tr')].filter(inert))].map(name),
    cards: cards.map(e => ({name: name(e), ...box(e)})),
    controls: controls.map(e => ({name: name(e), ...box(e)})),
    radii: [...cards, ...controls].map(e => ({r: radius(e), h: box(e).h})),
    spills: cards.flatMap(card => {
      const lines = [], w = document.createTreeWalker(card, NodeFilter.SHOW_TEXT), edge = card.getBoundingClientRect(), out = [];
      while (w.nextNode()) { const n = w.currentNode, t = n.textContent.trim(), r = document.createRange();
        // Text cut by an ellipsis or a scroller is laid out past its box but not drawn there.
        let cut = n.parentElement; while (cut !== card && getComputedStyle(cut).overflowX === 'visible') cut = cut.parentElement;
        if (!t || !vis(n.parentElement) || cut !== card || n.parentElement.closest('svg')) continue;
        r.selectNodeContents(n);
        for (const q of r.getClientRects()) if (q.width > 1) lines.push({t: t.slice(0, 28), q}); }
      lines.forEach((a, i) => {
        if (a.q.right > edge.right + 1 || a.q.left < edge.left - 1) out.push(`${a.t} (past its card)`);
        for (const b of lines.slice(i + 1)) {
          const x = Math.min(a.q.right, b.q.right) - Math.max(a.q.left, b.q.left), y = Math.min(a.q.bottom, b.q.bottom) - Math.max(a.q.top, b.q.top);
          if (x > 2 && y > Math.min(a.q.height, b.q.height) * 0.4) out.push(`${a.t} / ${b.t}`); } });
      return out; }),
    texts, ...(() => {
      // Apps often scroll an inner pane, not the page: its overflow counts, and its hidden height is needed for the full shot.
      let across = document.documentElement.scrollWidth - innerWidth, below = 0;
      for (let e = cards[0]; e && e !== document.body; e = e.parentElement)
        if (/auto|scroll/.test(getComputedStyle(e).overflowY)) {
          across = Math.max(across, e.scrollWidth - e.clientWidth); below = Math.max(below, e.scrollHeight - e.clientHeight); }
      return {overflow: across, below}; })(),
  };
}"""

DRAW_JS = r"""marks => {
  const root = document.createElement('div');
  root.style.cssText = 'position:absolute;inset:0;z-index:2147483647;pointer-events:none;font:600 11px/16px system-ui';
  for (const m of marks) {
    const c = m.kind === 'gap' ? '#e8420f' : '#1a56f0', d = document.createElement('div');
    d.style.cssText = `position:absolute;left:${m.x}px;top:${m.y}px;width:${m.w}px;height:${m.h}px;box-sizing:border-box;border:1px solid ${c};` +
      (m.kind === 'gap' ? `background:repeating-linear-gradient(135deg,${c}55 0 1px,${c}18 1px 5px)` : `background:${c}0d`);
    const l = document.createElement('span');
    l.textContent = m.label;
    l.style.cssText = `position:absolute;background:${c};color:#fff;border-radius:4px;padding:0 5px;white-space:nowrap;` +
      (m.kind === 'gap' ? 'left:50%;top:50%;transform:translate(-50%,-50%)' : 'right:4px;bottom:4px');
    d.append(l); root.append(d);
  }
  document.body.append(root);
}"""


def distinct(values, tol=1.0):
    """Collapse near-equal numbers (sub-pixel layout) into one representative each."""
    out = []
    for v in sorted(values):
        if not out or v - out[-1] > tol:
            out.append(v)
    return [round(v, 1) for v in out]


def rows_of(cards):
    """Cards whose vertical extents overlap form one row. A tall card next to a stack joins them all."""
    rows = []
    for c in sorted(cards, key=lambda c: (c["y"], c["x"])):
        if rows and c["y"] < max(k["y"] + k["h"] for k in rows[-1]) - 1:
            rows[-1].append(c)
        else:
            rows.append([c])
    return [sorted(r, key=lambda c: (c["x"], c["y"])) for r in rows]


def is_number(text):
    # "31h 20m", "98.6%", "$1,204": starts with a digit, a sign or a currency symbol.
    head = text.lstrip("+-−~<>≈ $€£¥")
    return bool(head) and head[0].isdigit()


def judge(m):
    """Return (failures, facts, marks) for one measured page. Pure, so it is tested without a browser.

    m["limit"] is the height in px the cards may reach, absent when it does not apply (phones)."""
    fails, facts, marks, gaps = [], [], [], []
    cards = m["cards"]
    if len(cards) < 2:
        return ["found %d cards: mark them with data-card or pass --card" % len(cards)], facts, marks
    rows = rows_of(cards)
    end = max(c["y"] + c["h"] for c in cards)
    facts.append(f"{len(cards)} cards, the last one ends at {end:.0f}px")
    if m.get("limit") and end > m["limit"]:
        fails.append(f"{len(cards)} cards end at {end:.0f}px, past the limit of {m['limit']:.0f}px: move blocks to their own page")
    if m.get("inert"):
        facts.append(f"CHECK {len(m['inert'])} rows or cards open nothing: " + "; ".join(m["inert"][:8]))
    for i, row in enumerate(rows, 1):
        left, right = min(c["x"] for c in row), max(c["x"] + c["w"] for c in row)
        stacked = any(abs(a["x"] - b["x"]) < 1 for k, a in enumerate(row) for b in row[k + 1:])
        row_gaps = []
        for a in row:
            marks.append({"kind": "box", "label": f"{a['w']:.0f} × {a['h']:.0f}", **{k: a[k] for k in "xywh"}})
            for b in row:
                dx, dy = b["x"] - (a["x"] + a["w"]), b["y"] - (a["y"] + a["h"])
                beside = dx >= 0 and min(a["y"] + a["h"], b["y"] + b["h"]) - max(a["y"], b["y"]) > 1
                below = dy >= 0 and min(a["x"] + a["w"], b["x"] + b["w"]) - max(a["x"], b["x"]) > 1
                # Only neighbours: no third card in between.
                if beside and not any(a["x"] + a["w"] <= c["x"] < b["x"] and c is not b and c["y"] < a["y"] + a["h"] and a["y"] < c["y"] + c["h"] for c in row):
                    row_gaps.append(dx)
                    marks.append({"kind": "gap", "label": f"{dx:.0f}", "x": a["x"] + a["w"], "y": max(a["y"], b["y"]), "w": dx,
                                  "h": min(a["y"] + a["h"], b["y"] + b["h"]) - max(a["y"], b["y"])})
                if below and not any(a["y"] + a["h"] <= c["y"] < b["y"] and c is not b and c["x"] < a["x"] + a["w"] and a["x"] < c["x"] + c["w"] for c in row):
                    row_gaps.append(dy)
        gaps += row_gaps
        heights = distinct([c["h"] for c in row])
        if not stacked and len(heights) > 1:
            fails.append(f"row {i}: card heights differ {heights}")
        facts.append(f"row {i}: " + " + ".join(f"{c['name']} {c['w']:.0f}" for c in row) + f" = {right - left:.0f} wide")
        if i > 1:
            top = max(c["y"] + c["h"] for c in rows[i - 2])
            dy = min(c["y"] for c in row) - top
            gaps.append(dy)
            marks.append({"kind": "gap", "label": f"{dy:.0f}", "x": left, "y": top, "w": right - left, "h": dy})
    lefts = distinct([min(c["x"] for c in r) for r in rows])
    rights = distinct([max(c["x"] + c["w"] for c in r) for r in rows])
    if len(lefts) > 1 or len(rights) > 1:
        fails.append(f"rows do not share their edges: left {lefts}, right {rights}")
    if len(distinct(gaps)) > 1:
        fails.append(f"{len(distinct(gaps))} different gaps between cards: {distinct(gaps)}")
    facts.append(f"card gaps {distinct(gaps)}")

    numbers = sorted(((t["size"], t["t"]) for t in m["texts"] if t["main"] and is_number(t["t"])), reverse=True)
    if not numbers:
        fails.append("no number in the main area: there is no hero metric")
    else:
        facts.append("biggest numbers " + ", ".join(f"{t!r} {s:.0f}px" for s, t in numbers[:3]))
        if len(numbers) > 1 and numbers[0][0] < numbers[1][0] * 1.25:
            fails.append(f"no hero metric: {numbers[0][1]!r} {numbers[0][0]:.0f}px against {numbers[1][1]!r} {numbers[1][0]:.0f}px")

    heights = distinct([c["h"] for c in m["controls"]])
    # A pill or circle reads as one "fully round" shape whatever its pixel radius.
    radii = distinct([r["r"] for r in m["radii"] if 0 < r["r"] < r["h"] / 2 - 0.5])
    sizes = distinct([t["size"] for t in m["texts"] if t["main"]], 0.4)
    for label, found, limit in (("control heights", heights, 4), ("radii", radii, 3), ("font sizes", sizes, 7)):
        facts.append(f"{label} {found}")
        if len(found) > limit:
            fails.append(f"{len(found)} {label}, at most {limit}: {found}")
    if m["spills"]:
        fails.append(f"{len(m['spills'])} texts overlap or leave their card: " + "; ".join(m["spills"][:3]))
    if m["overflow"] > 1:
        fails.append(f"page is {m['overflow']}px wider than the viewport")
    return fails, facts, marks


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("target")
    ap.add_argument("--out", default="redline")
    ap.add_argument("--width", type=int, default=1440)
    ap.add_argument("--height", type=int, default=1066)
    ap.add_argument("--card", default='[data-card], [data-slot="card"]')
    ap.add_argument("--main", default="main")
    ap.add_argument("--wait", type=int, default=2000, help="ms before measuring; raise it if tiles still load or move")
    ap.add_argument("--screens", type=float, default=2, help="how many screens tall the cards may be at 1024 px or wider")
    ap.add_argument("--storage-state", help="Playwright storage state JSON of a signed-in session")
    a = ap.parse_args()
    url = a.target
    if urlparse(url).scheme not in ("http", "https", "file"):
        p = Path(url).expanduser().resolve()
        if not p.exists():
            print(f"not a URL and not a file: {url}", file=sys.stderr)
            return 2
        url = p.as_uri()
    out = Path(a.out)
    shot = out / f"redline-{a.width}.png"
    try:
        from playwright.sync_api import sync_playwright

        with sync_playwright() as p:
            try:
                browser = p.chromium.launch()
            except Exception:
                browser = p.chromium.launch(channel="chrome")
            page = browser.new_page(viewport={"width": a.width, "height": a.height}, reduced_motion="reduce",
                                    storage_state=a.storage_state)
            page.goto(url)
            page.wait_for_timeout(a.wait)
            out.mkdir(parents=True, exist_ok=True)
            page.screenshot(path=out / f"clean-{a.width}.png")
            page.screenshot(path=out / f"grey-{a.width}.png", style="html { filter: grayscale(1) }")
            m = page.evaluate(MEASURE_JS, [a.card, a.main])
            if m["below"] > 1:
                page.set_viewport_size({"width": a.width, "height": a.height + round(m["below"])})
                page.wait_for_timeout(a.wait)
                m = page.evaluate(MEASURE_JS, [a.card, a.main])
            if a.width >= 1024:
                m["limit"] = a.screens * a.height
            fails, facts, marks = judge(m)
            page.evaluate(DRAW_JS, marks)
            page.screenshot(path=shot, full_page=True)
            browser.close()
    except Exception as e:
        print(f"could not run: {e}", file=sys.stderr)
        return 2
    for f in facts:
        print("  " + f)
    for f in fails:
        print("FAIL " + f)
    print(("FAIL" if fails else "PASS") + f"  {shot}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
