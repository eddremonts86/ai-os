#!/usr/bin/env python3
"""Put the brand font and exported SVG figures into a gen-html document, so nobody copies them by hand.

usage: python3 embed.py DOC.html

Write one marker per figure where it goes in the document:

    <!-- figure: diagrams/flow.svg | What the reader should take from it. -->

A chart or simple flow is drawn from JSON (see figures.py):

    <!-- chart: diagrams/velocity.json | What the reader should take from it. -->

Each marker becomes a <figure> with the SVG inline. Paths are relative to the document. If
flow-dark.svg sits next to flow.svg, both go in and the page shows the one that matches the theme.
The template's `/* font: space-grotesk */` comment becomes the embedded brand font.
"""
import base64
import html
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import figures  # noqa: E402

MARKER = re.compile(r"<!--\s*figure:\s*([^|>]+?\.svg)\s*(?:\|\s*(.*?))?\s*-->", re.S)
CHART = re.compile(r"<!--\s*chart:\s*([^|>]+?\.json)\s*(?:\|\s*(.*?))?\s*-->", re.S)
FONT_MARKER = "/* font: space-grotesk */"
FONT = Path(__file__).resolve().parent.parent / "assets" / "fonts" / "space-grotesk-latin.woff2"


def font_face():
    data = base64.b64encode(FONT.read_bytes()).decode("ascii")
    return ("@font-face { font-family: 'Space Grotesk'; font-weight: 300 700; font-display: swap; "
            f"src: url(data:font/woff2;base64,{data}) format('woff2'); }}")


def inline(path, theme):
    text = path.read_text(encoding="utf-8")
    start = text.find("<svg")
    if start < 0:
        raise ValueError(f"{path.name}: no <svg> element")
    svg = text[start:].strip()
    root_end = svg.index(">") + 1
    root = svg[:root_end]
    # A fixed width and height on the root would overflow narrow screens: the viewBox scales it.
    if "viewBox" in root:
        root = re.sub(r'\s(?:width|height)="[^"]*"', "", root)
    return root.replace("<svg", f'<svg class="{theme}"', 1) + svg[root_end:]


def wrap(svg, caption, kind):
    note = f"\n  <figcaption class=\"muted\">{html.escape(caption)}</figcaption>" if caption else ""
    return f'<figure class="{kind}">\n{svg}{note}\n</figure>'


def figure(base, match):
    path, caption = base / match.group(1), match.group(2)
    svg = inline(path, "on-light")
    dark = path.with_name(path.stem + "-dark.svg")
    if dark.is_file():
        svg += "\n" + inline(dark, "on-dark")
    return wrap(svg, caption, "diagram")


def chart(base, match):
    path = base / match.group(1)
    spec = json.loads(path.read_text(encoding="utf-8"))
    name = re.sub(r"[^A-Za-z0-9_-]", "-", path.stem)
    return wrap(figures.draw(spec, name), match.group(2), "plot")


def embed(document):
    document = Path(document)
    text = document.read_text(encoding="utf-8")
    text, count = MARKER.subn(lambda m: figure(document.parent, m), text)
    text, charts = CHART.subn(lambda m: chart(document.parent, m), text)
    count += charts
    if FONT_MARKER in text:
        text = text.replace(FONT_MARKER, font_face(), 1)
    document.write_text(text, encoding="utf-8")
    return count


def main(args):
    if len(args) != 1:
        print(__doc__.strip())
        return 2
    try:
        count = embed(args[0])
    except (OSError, ValueError, KeyError, TypeError) as e:
        print(f"FAIL  {e}")
        return 1
    print(f"ok  {count} figure(s) embedded in {args[0]}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
