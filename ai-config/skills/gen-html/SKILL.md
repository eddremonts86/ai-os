---
name: gen-html
description: 'Generate self-contained, responsive HTML documents (specs, plans, reports, reviews, comparisons, UI mocks) with diagrams and charts, from a description or a .md/.csv/.json file; exports to PDF or PNG. Preferred over Markdown for outputs >~50 lines, or when the user just says HTML. Not for HTML that ships in a product.'
argument-hint: 'Describe the document OR pass a .md/.mdx/.csv/.json file path to convert'
user-invocable: true
---

# gen-html — HTML Document Generator

One HTML file that opens anywhere, with or without a connection, and prints well.

## Why HTML over Markdown?

- **Information density**: tables, SVG diagrams, tabs, code and colour-coded status in one page.
- **Visual clarity**: large specs and plans are hard to read in Markdown; a sidebar, cards and tabs organize them.
- **Shareability**: send the file or open it in a browser. No renderer, no server, no connection.
- **Interactivity**: sortable tables, copy buttons, tabs, sliders where they help.

## When to Use

- Any plan, spec, or design document longer than 50 lines
- Converting an existing `.md` / `.mdx` file to a richer format
- Turning a `.csv` / `.json` export into a report someone can read
- Generating PR writeups, code review reports, incident reports
- Brainstorming explorations with side-by-side comparisons
- Reports for leadership, clients, or teams

## Procedure

### 1. Determine Input Type

| Scenario | Action |
| --- | --- |
| Description only | Generate from scratch |
| `.md` / `.mdx` file | Read it, convert the content, improve how it is shown |
| `.csv` / `.json` file | See "Data files" below |
| Description and file | The file is the content, the description refines it |

**Data files.** Compute totals, counts and extremes with a script, never by reading the rows, and
check them against the source. Lead with what the data says (two or three findings and one SVG chart), then
the table. Up to about 200 rows, show them all; above that, show the rows that matter, say how many are
left out and name the source file. Escape every value (`html.escape`): a cell can hold markup. Leave
out personal data and secrets the reader does not need.

### 2. Choose Document Type

| Type | Layout | Key components |
| --- | --- | --- |
| **Plan / Spec** | Sidebar nav | Title + problem statement, phases, timeline, checklist, code |
| **Report** | Single column | Summary cards, SVG charts, tables, findings |
| **Code Review / PR** | Annotated | Diff, severity badges, notes |
| **Exploration / Brainstorm** | Grid or tabs | Option cards, comparison tables, pros and cons |
| **Design Prototype** | Canvas-style | Interactive controls, live preview panels |

### 3. Write It to Communicate

The point is a document someone actually wants to read, not a landing page. Not for HTML that ships
as part of a product — that is normal frontend work.

- **Problem first.** Open with the user's original ask in plain language, then the outcome. Do not
  lead with an implementation inventory.
  - BAD: "Removed implicit workspace carryover from every new thread entry point."
  - GOOD: "New threads were ignoring your default work tree — fixed; your preference now always applies."
- **Spec, not marketing.** The title section states the subject; no marketing hero, no promo copy,
  no decorative chrome. Information-dense, scannable headings: context → findings/body → decisions →
  next steps. Timestamps on anything time-sensitive.
- **Labeled variants.** When presenting options, label them A, B, C… side by side in the same file
  so the user can answer "C plus D plus A". Never renumber between iterations; keep one stable file
  across revisions.
- **Keep it small.** Cap around 512KB.
- **Don't open a browser to verify unless asked.** Write the file, report the path, stop.

### 4. Start from the Base Template

Copy [assets/base.html](./assets/base.html) with `cp`, then edit the copy: fill `{{TITLE}}`, `{{TYPE}}`, `{{SUBTITLE}}` and `{{DATE}}`. Its
`<style>` holds the tokens, both themes, the components and the print rules; its `<script>` runs the
tabs, copy buttons, sortable tables and sidebar.

- **Nothing loads from outside the file.** No CDN, no remote fonts, images or scripts. The brand font is
  embedded by `embed.py` (section 6); icons and charts are inline SVG; a needed image is a `data:` URI.
- **Use the classes below.** There is no Tailwind, so utility classes do nothing. For anything
  else, add a few rules at the end of `<style>`, built on the tokens (`var(--primary)`, `var(--border)`).
- **Brand.** The tokens are the AI-OS brand. Work under another brand takes its tokens, first hit wins:
  `.ai-os/brand-tokens.md`, then the project's `DESIGN.md` or token block. Change the values in both themes,
  not the components, and delete the `/* font: space-grotesk */` line if that brand has another face.
- `lang` on `<html>` is the language of the document.

### 5. Components

```html
<!-- Cards in a responsive grid -->
<div class="grid">
  <div class="card"><h3>Title</h3><p>Content</p></div>
</div>

<!-- Key figures: two to four, each with its unit. Never more: then it is a table. -->
<div class="grid">
  <div class="card stat"><b>110</b><span>points in the best sprint</span></div>
</div>

<!-- Callout: the one recommendation or warning the reader must not miss -->
<div class="card callout"><h3>Recommendation</h3><p>Plan with the average, not the record.</p></div>

<!-- Badges: plain, info, success, warning, critical. The word carries the meaning, not the colour. -->
<span class="badge warning">Review</span>

<!-- Table. data-sortable is optional; data-value holds the raw number when the text is formatted. -->
<div class="table-wrap">
  <table data-sortable>
    <caption>Requests per service, December 2026</caption>
    <thead><tr><th scope="col">Service</th><th scope="col" class="num">Requests</th></tr></thead>
    <tbody><tr><td>api</td><td class="num" data-value="12400">12.4k</td></tr></tbody>
  </table>
</div>

<!-- Tabs: aria-controls points at the panel id -->
<div role="tablist" aria-label="Options">
  <button role="tab" id="tab-a" aria-controls="panel-a" aria-selected="true">Option A</button>
  <button role="tab" id="tab-b" aria-controls="panel-b">Option B</button>
</div>
<div role="tabpanel" id="panel-a" aria-labelledby="tab-a">...</div>
<div role="tabpanel" id="panel-b" aria-labelledby="tab-b">...</div>

<!-- Timeline and checklist: class="done" marks what is finished -->
<ol class="timeline"><li class="done"><h3>Phase 1: setup</h3><p>...</p></li><li>...</li></ol>
<ul class="checklist"><li class="done">Task completed</li><li>Task pending</li></ul>

<!-- Code: escape < and & inside <code> -->
<div class="code">
  <div><span>typescript</span><button type="button">Copy</button></div>
  <pre><code>const answer = 42;</code></pre>
</div>
```

Sidebar: one `<a href="#id">` per `<section id="id">`. For a short document, delete the `<aside>` and the
`layout` class.

### Make It Look Good

The template already carries the scale and spacing. For the rest, borrow from these skills; load the one
the document needs, not all of them.

| Need | Skill |
| --- | --- |
| Hierarchy, spacing, picking what stands out | `refactoring-ui` |
| Long text, tables of numbers, headings | `better-typography` |
| A document other people read and decide on | `two-layer-doc` (its order; this template) |
| Prose that does not sound generated | `humanizer` |

The landing-page skills (`taste-skill`, `soft-skill`, `minimalist-skill`, `brutalist-skill`,
`gpt-tasteskill`, `impeccable`) each impose their own look: do not use them here. `hallmark` only when named.

### 6. Charts and Diagrams

Add a figure only when it says something faster than a sentence or a table. One figure, one claim, and the
caption states the claim. To pick a chart form, follow the `saas-data-trust` skill.

| The figure | Draw it with | In the document |
| --- | --- | --- |
| A bar chart, a trend line, a simple left-to-right flow | `scripts/figures.py`, from JSON | Inline SVG |
| Any other diagram (sequence, ER, timeline, Sankey, branches, loops…) | `diagram-design` | Inline SVG |
| How real code works (source-backed, explorable) | `archify` | A link to its own HTML file, next to the document |
| A sparkline or a two-bar comparison | Hand-written inline SVG in the theme tokens | Inline SVG |

**Charts and simple flows:** save the data as JSON next to the document and put
`<!-- chart: velocity.json | The claim. -->` where the figure goes.

```json
{"type": "bar", "unit": "points", "labels": ["S1", "S2"], "values": [72, 88], "highlight": 1, "average": true}
```

```json
{"type": "flow",
 "columns": [[{"id": "a", "title": "Reader", "detail": "Browser"}], [{"id": "b", "title": "Server", "focus": true}]],
 "edges": [["a", "b", "HTTPS"]]}
```

`type` is `bar` (up to 16 values, with labels short enough to fit under each bar), `line` (up to 60) or `flow` (up to
12 nodes, titles up to 15 characters, details up to 21, edge labels up to 14). Values are shown as you give them, so
round them first. They are zero or more. `highlight` counts from 0; `average_label` translates
"Average". The colours come from the theme tokens, so never put any in the spec. Keep a table with the same
numbers in the document.

**Anything else:** `diagram-design` owns the skin, the layout budget and the accessible-SVG contract.

1. Draw it in **system font mode**, **light** variant (the page prints on white), and pass its own checks.
2. Export it: `python3 <diagram-design>/scripts/export_svg.py <figure>.html <figure>.svg --system-fonts`.
3. Put `<!-- figure: <figure>.svg | The claim. -->` where it goes.
4. For screen reading, also export the dark variant as `<figure>-dark.svg`: it is picked up by name.

Then run `python3 <skill>/scripts/embed.py <document>.html` and the check in section 9. Run it even with no
figures: it embeds the brand font. It stops on a marker it cannot read, and renames SVG ids that would collide.

### 7. Responsive Rules (non-negotiable)

1. Keep the viewport meta tag.
2. No fixed pixel widths on layout: use `.grid`, `%`, `rem`, `minmax()`.
3. Wide content scrolls inside its own box (`.table-wrap`, `.code`), never the page.
4. It must work at 375px wide with no horizontal scroll.

### 8. Output File Naming

| Input | Output |
| --- | --- |
| Description of a plan | `<slug>.plan.html` |
| `.md` / `.mdx` file | `<same-name>.html` |
| `.csv` / `.json` file, or a report | `<slug>.report.html` |
| Spec request | `SPEC.html` |

Save next to the input file, or in the project root when generating from scratch. Always write the file
to disk; never leave the HTML only in the chat.

### 9. Check It (mandatory)

Run the checker, with the path of this skill's folder:

```bash
python3 <skill>/scripts/check.py <file>.html
```

It fails if the page loads anything from outside, keeps a placeholder or a figure marker, has no viewport or title, or passes 512 KB. Fix
what it reports, then give the user the absolute path.

### 10. PDF or Image (only when asked)

The print rules already use light colours, open every tab and hide the controls. With Chrome or Chromium
(macOS: `/Applications/Google Chrome.app/Contents/MacOS/Google Chrome`):

```bash
"$CHROME" --headless --no-pdf-header-footer --print-to-pdf="$PWD/<name>.pdf" "file://$PWD/<file>.html"
"$CHROME" --headless --hide-scrollbars --window-size=1280,1600 --force-device-scale-factor=2 \
  --screenshot="$PWD/<name>.png" "file://$PWD/<file>.html"
```

The image covers the window only: raise the height for a longer page. Look at the result before
you hand it over.

### 11. Quality Checklist

- [ ] `check.py` passes
- [ ] Opens with a clear title and the problem statement, not a marketing hero
- [ ] Every number matches its source
- [ ] No horizontal scroll at 375px; readable in light and dark
- [ ] All code blocks have copy buttons
