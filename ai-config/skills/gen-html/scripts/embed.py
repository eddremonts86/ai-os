#!/usr/bin/env python3
"""Put exported SVG figures into a gen-html document, so nobody copies SVG by hand.

usage: python3 embed.py DOC.html

Write one marker per figure where it goes in the document:

    <!-- figure: diagrams/flow.svg | What the reader should take from it. -->

Each marker becomes a <figure> with the SVG inline. Paths are relative to the document.
"""
import html
import re
import sys
from pathlib import Path

MARKER = re.compile(r"<!--\s*figure:\s*([^|>]+?\.svg)\s*(?:\|\s*(.*?))?\s*-->", re.S)


def figure(base, match):
    path, caption = match.group(1), match.group(2)
    text = (base / path).read_text(encoding="utf-8")
    start = text.find("<svg")
    if start < 0:
        raise ValueError(f"{path}: no <svg> element")
    svg = text[start:].strip()
    # A fixed width and height on the root would overflow narrow screens: the viewBox scales it.
    root_end = svg.index(">") + 1
    root = svg[:root_end]
    if "viewBox" in root:
        root = re.sub(r'\s(?:width|height)="[^"]*"', "", root)
    note = f"\n  <figcaption class=\"muted\">{html.escape(caption)}</figcaption>" if caption else ""
    return f'<figure class="diagram">\n{root}{svg[root_end:]}{note}\n</figure>'


def embed(document):
    document = Path(document)
    text = document.read_text(encoding="utf-8")
    text, count = MARKER.subn(lambda m: figure(document.parent, m), text)
    document.write_text(text, encoding="utf-8")
    return count


def main(args):
    if len(args) != 1:
        print(__doc__.strip())
        return 2
    try:
        count = embed(args[0])
    except (OSError, ValueError) as e:
        print(f"FAIL  {e}")
        return 1
    print(f"ok  {count} figure(s) embedded in {args[0]}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
