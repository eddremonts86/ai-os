#!/usr/bin/env python3
"""Vendor diagram-design from an upstream checkout and put the AI-OS brand on it.

    python3 setup/refresh-diagram-design.py <upstream checkout> [destination]

The skin used to be patched in by hand, so every upstream release conflicted. Here it is data: one
colour map, one font map and a few text replacements. A replacement whose upstream text has changed
stops the run, so nothing reverts silently. Afterwards update the pin in VENDORED_FROM.md and run
setup/tests/test_diagram_design_skin.py.
"""
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEST = ROOT / "ai-config/skills/diagram-design"
OURS = {"VENDORED_FROM.md"}
LICENCES = {"LICENSE": "LICENSE-UPSTREAM.md", "THIRD_PARTY_LICENSES.md": "THIRD_PARTY_LICENSES.md"}
# Left out on purpose: one files public GitHub issues as the user, the other is an MCP server nobody registers.
DROPPED = {"scripts/report_issue.py", "references/reporting.md", "scripts/mcp_server.py"}

# Upstream value -> AI-OS value (context/global/06_brand.md). The light and dark registers use
# different upstream values, so one map serves both; `#bfc0c0` is the exception, see `skin()`.
COLOURS = {
    "rgba(191,69,32,0.08)": "rgba(179,238,85,0.22)",  # light accent-tint: only bright acid reads as a tint
    "rgba(240,138,89,0.10)": "rgba(179,238,85,0.12)",
    "#2d3142": "#08090e", "#f5f5f5": "#f4f5f9",
    "#ececec": "#e9eaf1", "#393e53": "#0f1119",
    "#4f5d75": "#53555d", "#5a6580": "#61636b", "#949eb2": "#7d8089",
    "#bf4520": "#4f7800", "#f08a59": "#b3ee55",
    "#2e5aa8": "#007583", "#739fdf": "#3bdfef",
    "#7c8f6f": "#008493", "#9caf8f": "#3bdfef",
    "#5e7a9b": "#ad1275", "#82a0c0": "#ff49b6",
    "#b8915a": "#9d6400", "#d3ad7a": "#ffb831",
    "#9c6b50": "#714ca6", "#b88670": "#b093e5",
    "#6e6479": "#61636b", "#8d8298": "#a2a4ae",
}
SILVER, SILVER_DARK, SILVER_LIGHT = "#bfc0c0", "#a2a4ae", "#c9cbd6"  # dark `muted`, light `rule-solid`
FONTS = [
    ("family=Geist+Mono", "family=JetBrains+Mono"), ("family=Geist", "family=Space+Grotesk"),
    ("Geist Mono", "JetBrains Mono"), ("Geist", "Space Grotesk"),
]

BRAND = """## 0. Brand resolution (AI-OS)

**The brand is already onboarded. Do not run the onboarding flow, and do not ask the user about tokens.**

This skill is one shared copy, linked into every project and every CLI. Upstream's first-run gate writes the
answer into `references/style-guide.md`; here that would change the skin everywhere and dirty the AI-OS repo.

Resolve tokens in this order, first hit wins:

1. **`.ai-os/brand-tokens.md`** in the project root or the nearest ancestor: work under another brand. Use it
   verbatim and ignore the rest.
2. A valid **`.diagram-design`** marker, read directly as [`references/profiles.md`](references/profiles.md)
   describes. Never `load`, `switch`, `reset` or `update` a profile into `references/style-guide.md`.
3. **[`references/style-guide.md`](references/style-guide.md)**, the AI-OS skin. This is the normal path, and it is
   **dark first**: start from `assets/template-dark.html` unless the diagram is for print or a light page.

The canonical brand is `context/global/06_brand.md` in the AI-OS repo. To change it, edit that file and the maps in
`setup/refresh-diagram-design.py` in the same commit. [`references/onboarding.md`](references/onboarding.md) serves
one purpose here: building a `.ai-os/brand-tokens.md` for another brand.

---

"""

DESCRIPTION = (
    'description: "Create branded diagrams as standalone HTML/SVG/PNG/PDF: architecture, flowchart, sequence, state '
    "machine, ER, timeline, swimlane, tree, org chart, git graph, Sankey, heatmap, Gantt, charts "
    "and 40 more. Also redraw .drawio, Mermaid, Excalidraw or PlantUML sources, onboard brand tokens from a website, "
    'or add callouts, motion or sketchy styling."\n'
)

# file -> [(pattern, replacement)]; each must match exactly once in the upstream text.
EDITS = {
    "SKILL.md": [
        (r"(?m)^description: .*\n", DESCRIPTION),
        (r"(?s)## 0\. .*?(?=## 1\. )", BRAND),
        (r", and never JetBrains Mono\.", "."),
        (r"Twelve helpers", "Ten helpers"),
        (r" `report_issue\.py`,", ""),
        (r"`plantuml_extract\.py`, and `mcp_server\.py`", "and `plantuml_extract.py`"),
        (r"(?s)\n+---\n+## 13\. Reporting a Problem With the Skill.*$", "\n"),
        (r"\*\*Minimal light\*\* \(default\)", "**Minimal light**"),
        (r"\*\*Minimal dark\*\* \|", "**Minimal dark** (default in AI-OS) |"),
        (r"Copy the variant closest to what you want \(`assets/template\.html` for minimal",
         "Copy the variant closest to what you want (`assets/template-dark.html` for minimal, `assets/template.html` "
         "for print or a light page"),
    ],
    "references/drawing-checklist.md": [
        (r"\| JetBrains Mono as blanket", "| Mono as blanket"),
        (r" No JetBrains Mono\?", " Mono on technical content only?"),
    ],
    "references/type-heatmap.md": [
        (r"Flip text color to paper when fill opacity ≥ 0\.40 \(.*?\)",
         "Flip text color to paper when fill opacity ≥ 0.50 on dark paper or ≥ 0.55 on light paper (4.5:1 either side)"),
    ],
    "references/style-guide.md": [
        (r"(?m)^Default skin is .*$",
         "**This is the AI-OS skin** (see [`../VENDORED_FROM.md`](../VENDORED_FROM.md)): near-black paper, ink-white "
         "text, one acid accent, cyan links. It is **dark first**: use the dark column unless the diagram is for print "
         "or a light page. Never edit it for one project; the canonical source is `context/global/06_brand.md` in the "
         "AI-OS repo."),
        (r"(?m)^> \*\*Brand palette source:\*\*.*$",
         "> **Brand palette source:** `context/global/06_brand.md`. The light `accent` and `link` are darker members of "
         "the acid and cyan families, because the bright values are unreadable on light paper; bright acid survives "
         "there only as `accent-tint`. `soft` and the light values are derived to pass the contrast contract below, and "
         "`series-4` is a derived violet because the brand names four non-accent hues and radar needs five."),
        (r"(?m)^- \*\*Current defaults:\*\*.*$",
         "- **Current values:** dark `ink` 18.26:1, `muted` 8.01:1, `soft` 5.04:1, `accent` 14.47:1, `link` 12.30:1 on "
         "`#08090e`; light `ink` 18.26:1, `muted` 6.82:1, `soft` 5.50:1, `accent` 4.80:1, `link` 4.98:1 on `#f4f5f9`."),
        (r" \*\*Never JetBrains Mono\*\* as a blanket \"dev\" font\.", " Never use mono as a blanket \"dev\" font."),
        (r"Geist and Geist Mono ship Cyrillic \(.*?\), so names, sublabels,",
         "JetBrains Mono ships Cyrillic and Space Grotesk does not, so names extend the family "
         "(`'Space Grotesk', 'Noto Sans', sans-serif`) while sublabels,"),
        (r"\(burnt-tangerine\)", "(acid, darkened)"),
    ],
}
NAMES = {"(white-smoke)": "(ink-white)", "(jet-black)": "(void)", "(blue-slate)": "", "(silver)": "",
         "(sage)": "", "(dusty-blue)": "", "(mustard)": "", "(rust-brown)": "", "(slate)": ""}

COMMENTS = {"white-smoke": "ink-white", "jet-black": "void", "blue-slate": "muted", "burnt-tangerine": "acid, darkened",
            "deep warm charcoal": "void", "warm off-white": "ink-white"}


def heatmap_text(text: str) -> str:
    """Near-black paper moves the point where a cell's number must switch from ink to paper colour."""
    for ink, paper, flip in (("#f4f5f9", "#08090e", 0.50), ("#08090e", "#f4f5f9", 0.55)):
        rgb = ",".join(str(int(ink[i:i + 2], 16)) for i in (1, 3, 5))
        text = re.sub(rf'(fill="rgba\({rgb},(0\.\d+)\)"/>\s*<text [^>]*fill="){paper}"',
                      lambda m: m[1] + (ink if float(m[2]) < flip else paper) + '"', text)
    return text


def edit(name: str, text: str) -> str:
    for pattern, new in EDITS.get(name, []):
        text, hits = re.subn(pattern, lambda _: new, text)
        if hits != 1:
            sys.exit(f"{name}: expected one match, found {hits}: {pattern}\nUpstream changed; update EDITS.")
    return text


def skin(name: str, text: str) -> str:
    """Swap upstream's colours and fonts. `name` is the path inside the skill."""
    if name.startswith("references/presets/") or "terminal" in name:
        return text  # complete skins of their own
    text = re.sub(r"rgba\(\s*(\d+),\s*(\d+),\s*(\d+),\s*", r"rgba(\1,\2,\3,", text)
    table = {**COLOURS, SILVER: SILVER_DARK if "-dark" in name else SILVER_LIGHT}
    # `muted` is only ever silver on dark paper, including in files that carry both registers.
    text = re.sub(rf"(muted[`:][^\n;]*?){SILVER}", rf"\g<1>{SILVER_DARK}", text)
    for old, new in table.items():
        text = re.sub(re.escape(old), new, text, flags=re.I)
        if old.startswith("#"):
            rgb, to = (",".join(str(int(h[i:i + 2], 16)) for i in (1, 3, 5)) for h in (old, new))
            text = text.replace(f"rgba({rgb},", f"rgba({to},")
    for old, new in FONTS:
        text = text.replace(old, new)
    if name.endswith("style-guide.md"):
        for old, new in NAMES.items():
            text = text.replace(" " + old, " " + new if new else "")
    for old, new in COMMENTS.items():
        text = text.replace(f"/* {old} */", f"/* {new} */")
    if "example-heatmap" in name:
        text = heatmap_text(text)
    # Upstream calls the accent "coral", in prose, captions and class names alike.
    text = re.sub(r"\b([Cc])oral(?: \(accent\)| [Aa]ccent\b|\b)", lambda m: "Accent" if m[1] == "C" else "accent", text)
    return text


def main() -> None:
    if len(sys.argv) not in (2, 3):
        sys.exit(__doc__)
    source = Path(sys.argv[1]) / "skills/diagram-design"
    dest = Path(sys.argv[2]) if len(sys.argv) == 3 else DEST
    if not (source / "SKILL.md").is_file():
        sys.exit(f"No diagram-design skill under {source}")
    files = {}
    for path in sorted(source.rglob("*")):
        if path.is_symlink():
            sys.exit(f"Refusing a symlink from upstream: {path}")
        if path.is_file() and "__pycache__" not in path.parts:
            name = path.relative_to(source).as_posix()
            if name in DROPPED:
                continue
            files[name] = skin(name, edit(name, path.read_text(encoding="utf-8")))
    for upstream, ours in LICENCES.items():
        files[ours] = (Path(sys.argv[1]) / upstream).read_text(encoding="utf-8")
    dest.mkdir(parents=True, exist_ok=True)
    for old in dest.iterdir():  # only after every edit has succeeded
        if old.name not in OURS:
            shutil.rmtree(old) if old.is_dir() else old.unlink()
    for name, text in files.items():
        (dest / name).parent.mkdir(parents=True, exist_ok=True)
        (dest / name).write_text(text, encoding="utf-8")
    print(f"{len(files)} files written to {dest}")


if __name__ == "__main__":
    main()
