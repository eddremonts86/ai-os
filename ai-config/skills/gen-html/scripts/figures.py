"""Draw charts and simple flow diagrams as inline SVG from a small JSON spec.

No colour lives here: every mark has a class that assets/base.html styles with the theme tokens, so
one drawing follows light, dark, print and another brand's tokens.

    {"type": "bar",  "unit": "puntos", "labels": ["S1"], "values": [72], "highlight": 0, "average": true}
    {"type": "line", ...the same keys...}
    {"type": "flow", "columns": [[{"id": "a", "title": "Reader", "detail": "Browser", "focus": false}]],
     "edges": [["a", "b", "HTTPS"]]}
"""
import html
import math

W, H, LEFT, RIGHT, TOP, BOTTOM = 720, 320, 44, 16, 32, 32
MAX_TITLE, MAX_DETAIL, MAX_EDGE = 15, 21, 14
DIGIT = 7.5  # width of one 12px character, rounded up: a label may get extra room, never too little


def esc(value):
    return html.escape(str(value))


def num(value):
    """The value as given, without float noise (0.1 + 0.2 is 0.3). Never rounded: 0.04 must not read as 0."""
    return f"{float(f'{value:.12g}'):,}" if value % 1 else f"{value:,.0f}"


def nice_step(top, lines=4):
    raw = top / lines
    base = 10 ** math.floor(math.log10(raw))
    return next(m * base for m in (1, 2, 2.5, 5, 10) if m * base >= raw)


def svg(width, height, label, body):
    return (f'<svg class="chart" viewBox="0 0 {width} {height}" role="img" aria-label="{esc(label)}" '
            f'xmlns="http://www.w3.org/2000/svg">{body}</svg>')


def plot(spec, name):
    labels, values = spec.get("labels") or [], spec.get("values") or []
    if not values or len(labels) != len(values):
        raise ValueError(f"{name}: needs as many labels as values, and at least one")
    if not all(isinstance(v, (int, float)) and 0 <= v < math.inf for v in values):
        raise ValueError(f"{name}: values must be numbers, zero or more")
    line = spec["type"] == "line"
    if len(values) > (60 if line else 16):
        raise ValueError(f"{name}: too many points to read; group them or use a table")
    unit, focus = spec.get("unit", ""), spec.get("highlight")
    if focus is not None and focus not in range(len(values)):
        raise ValueError(f"{name}: highlight must be the position of one value, from 0")
    step = nice_step(max(values) or 1)
    top = step * math.ceil((max(values) or 1) / step)
    ticks = [i * step for i in range(round(top / step) + 1)]
    left = max(LEFT, 14 + DIGIT * max(len(num(t)) for t in ticks))
    plot_w, plot_h = W - left - RIGHT, H - TOP - BOTTOM
    base = TOP + plot_h
    y = lambda v: base - v / top * plot_h
    slot = plot_w / len(values)
    x = [left + slot * (i + 0.5) for i in range(len(values))]
    room = lambda i, text, char: min(max(x[i], len(text) * char / 2), W - len(text) * char / 2)  # keep it inside
    out = [f'<defs><linearGradient id="{name}-fill" x1="0" y1="0" x2="0" y2="1">'
           '<stop offset="0" class="stop-top"/><stop offset="1" class="stop-bottom"/></linearGradient></defs>']
    for tick in ticks:
        out.append(f'<line class="{"axis" if tick == 0 else "gridline"}" x1="{left}" x2="{W - RIGHT}" '
                   f'y1="{y(tick):.1f}" y2="{y(tick):.1f}"/><text class="tick" x="{left - 10}" '
                   f'y="{y(tick) + 4:.1f}" text-anchor="end">{num(tick)}</text>')
    longest = max(len(str(label)) for label in labels)
    every = max(math.ceil(len(values) / 12), math.ceil((longest * DIGIT + 4) / slot)) if line else 1
    if not line and longest * DIGIT + 4 > slot:
        raise ValueError(f"{name}: with {len(values)} bars a label has room for {int((slot - 4) / DIGIT)} characters; "
                         "shorten the labels or use a table")
    for i, label in enumerate(labels):
        if i % every == 0:
            out.append(f'<text class="tick{" focus" if i == focus else ""}" x="{room(i, str(label), DIGIT):.1f}" y="{H - 8}" '
                       f'text-anchor="middle">{esc(label)}</text>')
    # Selective labels: the highlighted point, or else the last (line) or the largest (bar).
    shown = focus if focus is not None else (len(values) - 1 if line else values.index(max(values)))
    if line:
        path = " L".join(f"{x[i]:.1f} {y(v):.1f}" for i, v in enumerate(values))
        out.append(f'<path class="area" fill="url(#{name}-fill)" d="M{path} L{x[-1]:.1f} {base} L{x[0]:.1f} {base}Z"/>'
                   f'<path class="line" d="M{path}"/>')
    for i, value in enumerate(values):
        tip = f'{labels[i]}: {num(value)} {unit}'.strip()
        if line:
            out.append(f'<g class="mark" data-tip="{esc(tip)}"><rect class="hit" x="{x[i] - slot / 2:.1f}" y="{TOP}" '
                       f'width="{slot:.1f}" height="{plot_h}"/><circle class="dot{" focus" if i == shown else ""}" '
                       f'cx="{x[i]:.1f}" cy="{y(value):.1f}" r="4"/></g>')
        else:
            width = min(slot * 0.62, 56)
            edge, height = x[i] - width / 2, base - y(value)
            r = min(6, height, width / 2)
            out.append(f'<g class="mark" data-tip="{esc(tip)}"><rect class="hit" x="{x[i] - slot / 2:.1f}" y="{TOP}" '
                       f'width="{slot:.1f}" height="{plot_h}"/><path class="bar{" focus" if i == shown else ""}" '
                       f'd="M{edge:.1f} {base}v{-(height - r):.1f}q0 {-r:.1f} {r:.1f} {-r:.1f}h{width - 2 * r:.1f}'
                       f'q{r:.1f} 0 {r:.1f} {r:.1f}v{height - r:.1f}z"/></g>')
    out.append(f'<text class="value" x="{room(shown, num(values[shown]), 10):.1f}" y="{y(values[shown]) - 10:.1f}" text-anchor="middle">'
               f'{num(values[shown])}</text>')
    mean = sum(values) / len(values)
    if spec.get("average"):
        whole = mean >= 10 and all(v % 1 == 0 for v in values)
        shown_mean = round(mean, 0 if whole or not mean else max(0, 2 - math.floor(math.log10(mean))))
        out.append(f'<line class="average" x1="{left}" x2="{W - RIGHT}" y1="{y(mean):.1f}" y2="{y(mean):.1f}"/>'
                   f'<text class="average-label" x="{W - RIGHT}" y="14" text-anchor="end">'
                   f'┄ {esc(spec.get("average_label", "Average"))} {num(shown_mean)}</text>')
    summary = ", ".join(f"{l} {num(v)}" for l, v in zip(labels, values))
    return svg(W, H, f"{unit}: {summary}".lstrip(": "), "".join(out))


def label_width(label):
    return len(label) * 6.6 + 16


def hits(boxes, x1, y1, x2, y2, label):
    """Does the direct curve, or its label, touch one of the (left, top, right, bottom) boxes?"""
    points = []
    for i in range(41):
        t = i / 40
        ease = 3 * t * t - 2 * t ** 3
        points.append((x1 + (x2 - x1) * (1.5 * t * (1 - t) + t ** 3), y1 + (y2 - y1) * ease, 6, 6))
    if label:
        points.append(((x1 + x2) / 2, (y1 + y2) / 2, label_width(label) / 2 + 4, 14))
    return any(l - w < px < r + w and t - h < py < b + h for px, py, w, h in points for l, t, r, b in boxes)


def flow(spec, name):
    node_w, node_h, gap_x, gap_y, pad = 148, 72, 72, 24, 8
    links = [(list(edge) + [""])[:3] for edge in spec.get("edges") or []]
    for source, target, label in links:
        if len(label) > MAX_EDGE:
            raise ValueError(f"{name}: '{label}' is too long for an edge (up to {MAX_EDGE} characters)")
        gap_x = max(gap_x, label_width(label) + 12 if label else 0)  # the label sits between two columns
    columns = spec.get("columns") or []
    if not columns or sum(map(len, columns)) > 12:
        raise ValueError(f"{name}: a flow takes 1 to 12 nodes; use diagram-design for more")
    rows = max(map(len, columns))
    width = 2 * pad + len(columns) * node_w + (len(columns) - 1) * gap_x
    height = 2 * pad + rows * node_h + (rows - 1) * gap_y
    place, nodes = {}, []
    for c, column in enumerate(columns):
        offset = (height - len(column) * node_h - (len(column) - 1) * gap_y) / 2
        for r, node in enumerate(column):
            title, detail = node.get("title", ""), node.get("detail", "")
            if len(title) > MAX_TITLE or len(detail) > MAX_DETAIL:
                raise ValueError(f"{name}: '{title or detail}' is too long (title {MAX_TITLE}, detail {MAX_DETAIL})")
            px, py = pad + c * (node_w + gap_x), offset + r * (node_h + gap_y)
            place[node["id"]] = (c, px, py)
            nodes.append(f'<g class="node{" focus" if node.get("focus") else ""}">'
                         f'<rect x="{px}" y="{py:.1f}" width="{node_w}" height="{node_h}" rx="14"/>'
                         f'<text class="node-title" x="{px + 14}" y="{py + 32:.1f}">{esc(title)}</text>'
                         f'<text class="node-detail" x="{px + 14}" y="{py + 52:.1f}">{esc(detail)}</text></g>')
    edges, texts = [], []
    for source, target, label in links:
        if source not in place or target not in place:
            raise ValueError(f"{name}: edge {source} -> {target} names a missing node")
        (c1, x1, y1), (c2, x2, y2) = place[source], place[target]
        if c2 <= c1:
            raise ValueError(f"{name}: edges go left to right ({source} -> {target})")
        x1, y1, y2 = x1 + node_w, y1 + node_h / 2, y2 + node_h / 2
        mid, ly = (x1 + x2) / 2, (y1 + y2) / 2
        path = f"C{mid} {y1:.1f} {mid} {y2:.1f} {x2 - 3} {y2:.1f}"
        between = [(px, py, px + node_w, py + node_h) for c, px, py in place.values() if c1 < c < c2]
        if hits(between, x1, y1, x2, y2, label):  # go round: a lane of its own under every node
            ly, height = height + 10, height + 30
            down, up = x1 + gap_x / 2, x2 - gap_x / 2
            path = (f"C{down} {y1:.1f} {down} {ly:.1f} {x1 + gap_x} {ly:.1f}H{x2 - gap_x}"
                    f"C{up} {ly:.1f} {up} {y2:.1f} {x2 - 3} {y2:.1f}")
        edges.append(f'<path class="edge" marker-end="url(#{name}-arrow)" d="M{x1} {y1:.1f}{path}"/>')
        if label:
            w = label_width(label)
            texts.append(f'<g class="edge-label"><rect x="{mid - w / 2:.1f}" y="{ly - 10:.1f}" width="{w:.1f}" '
                         f'height="20" rx="10"/><text x="{mid}" y="{ly + 4:.1f}" text-anchor="middle">{esc(label)}</text></g>')
    arrow = (f'<defs><marker id="{name}-arrow" viewBox="0 0 8 8" refX="6" refY="4" markerWidth="7" markerHeight="7" '
             'orient="auto"><path class="arrow" d="M0 0L8 4L0 8z"/></marker></defs>')
    label = "; ".join(f"{e[0]} to {e[1]}" for e in links) or "Diagram"
    return svg(width, height, label, arrow + "".join(edges) + "".join(nodes) + "".join(texts))


def draw(spec, name):
    kinds = {"bar": plot, "line": plot, "flow": flow}
    if spec.get("type") not in kinds:
        raise ValueError(f"{name}: type must be one of {', '.join(kinds)}")
    return kinds[spec["type"]](spec, name)
