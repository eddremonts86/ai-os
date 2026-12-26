#!/usr/bin/env python3
"""Check that a generated HTML document really is one self-contained file.

usage: python3 check.py FILE.html [FILE.html ...]

Exits 1 if a file loads anything from outside itself, keeps a {{PLACEHOLDER}}, lacks the viewport
tag or a title, or is over 512 KB. Ordinary <a href> links are fine: they load nothing.
"""
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

MAX_BYTES = 512 * 1024
INLINE = ("data:", "#", "blob:", "about:")
LOADING_ATTRS = {"src", "srcset", "poster", "data", "background"}
CSS_LOAD = re.compile(r"@import\s+(?:url\()?\s*['\"]?([^'\")\s;]+)|url\(\s*['\"]?([^'\")]+)", re.I)
JS_LOAD = re.compile(r"(?:\bfetch|\bimport|\bimportScripts)\s*\(\s*['\"`]([^'\"`]+)|\bfrom\s+['\"]([^'\"]+)", re.I)


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.problems, self.inside, self.viewport, self.title = [], None, False, ""

    def load(self, what, url):
        url = (url or "").strip()
        if url and not url.lower().startswith(INLINE):
            self.problems.append(f"line {self.getpos()[0]}: {what} loads {url[:100]}")

    def css(self, what, text):
        for a, b in CSS_LOAD.findall(text):
            self.load(what, a or b)

    def handle_starttag(self, tag, attrs):
        attrs = {k: v or "" for k, v in attrs}
        self.inside = tag
        if tag == "meta" and attrs.get("name", "").lower() == "viewport":
            self.viewport = True
        if tag == "link" and attrs.get("rel", "").lower() not in ("canonical", "author", "license"):
            self.load("<link>", attrs.get("href"))
        if tag in ("use", "image"):
            self.load(f"<{tag}>", attrs.get("href") or attrs.get("xlink:href"))
        for name in LOADING_ATTRS & attrs.keys():
            if name == "srcset":
                # A data: URI holds a comma, so split only where a comma ends a candidate.
                for part in re.split(r",\s+", attrs[name]):
                    self.load(f"<{tag} srcset>", part.split()[0] if part.split() else "")
            elif name != "data" or tag == "object":
                self.load(f"<{tag} {name}>", attrs[name])
        self.css(f"<{tag} style>", attrs.get("style", ""))

    def handle_endtag(self, tag):
        self.inside = None

    def handle_data(self, data):
        if self.inside == "style":
            self.css("<style>", re.sub(r"/\*.*?\*/", "", data, flags=re.S))
        elif self.inside == "script":
            for a, b in JS_LOAD.findall(data):
                self.load("<script>", a or b)
        elif self.inside == "title":
            self.title += data


def check(path):
    raw = Path(path).read_bytes()
    text = raw.decode("utf-8")
    page = Page()
    page.feed(text)
    page.close()
    problems = page.problems
    problems += [f"placeholder left: {p}" for p in sorted(set(re.findall(r"\{\{(?:TITLE|TYPE|SUBTITLE|DATE)\}\}", text)))]
    if not page.viewport:
        problems.append("no viewport meta tag")
    if not page.title.strip():
        problems.append("no <title>")
    if len(raw) > MAX_BYTES:
        problems.append(f"{len(raw) // 1024} KB, over the {MAX_BYTES // 1024} KB limit")
    return problems


def main(paths):
    if not paths:
        print(__doc__.strip())
        return 2
    failed = 0
    for path in paths:
        try:
            problems = check(path)
        except (OSError, UnicodeDecodeError) as e:
            problems = [str(e)]
        failed += bool(problems)
        print(f"{'FAIL' if problems else 'ok'}  {path}")
        for p in problems:
            print(f"      {p}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
