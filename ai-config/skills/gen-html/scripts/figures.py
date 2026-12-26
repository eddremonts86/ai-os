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
MAX_TITLE, MAX_DETAIL = 15, 21


def esc(value):
    return html.escape(str(value))


def num(value):
    return f"{value:,.1f}".rstrip("0").rstrip(".") if value % 1 else f"{value:,.0f}"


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
    if not all(isinstance(v, (int, float)) and v >= 0 for v in values):
        raise ValueError(f"{name}: values must be numbers, zero or more")
    line = spec["type"] == "line"
    if len(values) > (60 if line else 16):
        raise ValueError(f"{name}: too many points to read; group them or use a table")
    unit, focus = spec.get("unit", ""), spec.get("highlight")
    if focus is not None and focus not in range(len(values)):
        raise ValueError(f"{name}: highlight must be the position of one value, from 0")
    step = nice_step(max(values) or 1)
    top = step * math.ceil((max(values) or 1) / step)
    plot_w, plot_h = W - LEFT - RIGHT, H - TOP - BOTTOM
    base = TOP + plot_h
    y = lambda v: base - v / top * plot_h
    slot = plot_w / len(values)
    x = [LEFT + slot * (i + 0.5) for i in range(len(values))]
    out = [f'<defs><linearGradient id="{name}-fill" x1="0" y1="0" x2="0" y2="1">'
           '<stop offset="0" class="stop-top"/><stop offset="1" class="stop-bottom"/></linearGradient></defs>']
    tick = 0
    while tick <= top + step / 2:
        out.append(f'<line class="{"axis" if tick == 0 else "gridline"}" x1="{LEFT}" x2="{W - RIGHT}" '
                   f'y1="{y(tick):.1f}" y2="{y(tick):.1f}"/><text class="tick" x="{LEFT - 10}" '
                   f'y="{y(tick) + 4:.1f}" text-anchor="end">{num(tick)}</text>')
        tick += step
    every = math.ceil(len(values) / 12)
    for i, label in enumerate(labels):
        if i % every == 0:
            out.append(f'<text class="tick{" focus" if i == focus else ""}" x="{x[i]:.1f}" y="{H - 8}" '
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
            left, height = x[i] - width / 2, base - y(value)
            r = min(6, height, width / 2)
            out.append(f'<g class="mark" data-tip="{esc(tip)}"><rect class="hit" x="{x[i] - slot / 2:.1f}" y="{TOP}" '
                       f'width="{slot:.1f}" height="{plot_h}"/><path class="bar{" focus" if i == shown else ""}" '
                       f'd="M{left:.1f} {base}v{-(height - r):.1f}q0 {-r:.1f} {r:.1f} {-r:.1f}h{width - 2 * r:.1f}'
                       f'q{r:.1f} 0 {r:.1f} {r:.1f}v{height - r:.1f}z"/></g>')
    out.append(f'<text class="value" x="{x[shown]:.1f}" y="{y(values[shown]) - 10:.1f}" text-anchor="middle">'
               f'{num(values[shown])}</text>')
    mean = sum(values) / len(values)
    if spec.get("average"):
        out.append(f'<line class="average" x1="{LEFT}" x2="{W - RIGHT}" y1="{y(mean):.1f}" y2="{y(mean):.1f}"/>'
                   f'<text class="average-label" x="{W - RIGHT}" y="14" text-anchor="end">'
                   f'┄ {esc(spec.get("average_label", "Average"))} {num(round(mean, 0 if mean >= 10 else 1))}</text>')
    summary = ", ".join(f"{l} {num(v)}" for l, v in zip(labels, values))
    return svg(W, H, f"{unit}: {summary}".lstrip(": "), "".join(out))


def flow(spec, name):
    node_w, node_h, gap_x, gap_y, pad = 148, 72, 72, 24, 8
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
    for edge in spec.get("edges") or []:
        source, target, label = (list(edge) + [""])[:3]
        if source not in place or target not in place:
            raise ValueError(f"{name}: edge {source} -> {target} names a missing node")
        (c1, x1, y1), (c2, x2, y2) = place[source], place[target]
        if c2 <= c1:
            raise ValueError(f"{name}: edges go left to right ({source} -> {target})")
        x1, y1, y2 = x1 + node_w, y1 + node_h / 2, y2 + node_h / 2
        mid = (x1 + x2) / 2
        edges.append(f'<path class="edge" marker-end="url(#{name}-arrow)" '
                     f'd="M{x1} {y1:.1f}C{mid} {y1:.1f} {mid} {y2:.1f} {x2 - 3} {y2:.1f}"/>')
        if label:
            w = len(label) * 6.6 + 16
            ly = (y1 + y2) / 2
            texts.append(f'<g class="edge-label"><rect x="{mid - w / 2:.1f}" y="{ly - 10:.1f}" width="{w:.1f}" '
                         f'height="20" rx="10"/><text x="{mid}" y="{ly + 4:.1f}" text-anchor="middle">{esc(label)}</text></g>')
    arrow = (f'<defs><marker id="{name}-arrow" viewBox="0 0 8 8" refX="6" refY="4" markerWidth="7" markerHeight="7" '
             'orient="auto"><path class="arrow" d="M0 0L8 4L0 8z"/></marker></defs>')
    label = "; ".join(f"{e[0]} to {e[1]}" for e in spec.get("edges") or []) or "Diagram"
    return svg(width, height, label, arrow + "".join(edges) + "".join(nodes) + "".join(texts))


def draw(spec, name):
    kinds = {"bar": plot, "line": plot, "flow": flow}
    if spec.get("type") not in kinds:
        raise ValueError(f"{name}: type must be one of {', '.join(kinds)}")
    return kinds[spec["type"]](spec, name)
