"""Draw a flowchart as SVG, in a light and a dark theme, from the assets alone.

    from diagram import draw
    svg = draw(spec, "light")   # or "dark"

A spec is a dict, often read from JSON:

    {"title": "Short name of the diagram",
     "desc": "What it shows, in one or two sentences, for a screen reader.",
     "nodes": [{"id": "a", "text": "Title\\nOne line under it", "col": 0, "row": 0,
                "shape": "process", "kind": "you" | "ai" | "server" | "check" | "advisor",
                "color": "blue", "icon": "lock", "tag": "OWN LABEL", "step": 1,
                "animation": "default" | "none" | "blink" | "lift" | "spin"}],
     "edges": [{"from": "a", "to": "b", "label": "optional", "tone": "pass" | "fail",
                "end": "straight-pulse", "start": "aggregation",
                "loop": "left" | "right" | "above" | "below", "route": "vhv" | "vh" | "hv"}],
     "names": {"server": "GitHub"},
     "heading": "A title drawn over the diagram",
     "groups": [{"label": "The server", "nodes": ["a", "b"], "kind": "server",
                 "color": "cyan", "frame": "frame-rounded-wide", "type": "[Software System]"}]}

The design:
- Every line is an asset (diagram/assets.py): the words are the only thing drawn here.
- "shape" names the asset of a node. The flowchart shapes hold their words inside:
  "process" (the default), "terminal" (start or end), "decision", "data" (in or out),
  "document", "stored-data", "subprocess", "delay", "manual-operation", "manual",
  "display", "preparation", "internal-storage", "loop-limit", "off-page", "hexagon-tall",
  and the UML boxes "activity", "use-case", "component", and "note". Any other asset,
  such as "actor", "server", or "database", stands over its words. All nodes of one shape
  have one size.
- "kind" says who acts, and sets the accent and the icon over the title. "color" sets
  another accent: blue, purple, cyan, orange, or pink. "icon" picks another asset for the
  icon. A small label over the title names the kind (YOU, AI, SERVER, CHECK, ADVISOR);
  "names" renames those labels, "step" adds STEP n, and "tag" replaces the label.
- "animation": the asset's own motion by default, in its turn with the other shapes;
  "none" keeps it still; "blink", "lift", and "spin" move it as a whole.
- Nodes sit on a grid of columns and rows.
- An arrow is a connector asset along its route, in the accent of the node it leaves.
  "end" names the file of its line and head: "straight-pulse" (the default), "directed",
  "message", "reply" (dashed), "association" (no head), "inheritance", "realization",
  "dependency", "composition", or "aggregation". "start" puts a head at the start too.
  "tone" gives an arrow that passes the cyan accent, and one that fails the pink.
- An arrow is straight, or bends at right angles with the round corner of the elbow
  connector. "route" picks the bends between two rows and two columns: "vhv" (the
  default) goes down, across, down; "vh" goes up or down, then across; "hv" goes
  across, then up or down. "loop" sends an arrow back, out to one side in its own lane.
- A label may have two lines, split by "\\n".
- "groups" draw a frame asset round their nodes, with the label and its "type" over the
  top left inside it. "frame" picks the frame: frame-rounded-wide (the default),
  frame-dashed-wide, frame-double-wide, frame-box-wide, and the other frames. Groups may
  nest; an inner one holds a subset of the outer one's nodes, or the same nodes when it
  is listed later.
- "heading" draws a title in bold over the top left of the diagram.

The output is plain SVG: real text, a viewBox, role="img" with a title and a
description named by aria-labelledby, no scripts, and no external files.
"""

from itertools import pairwise
from xml.sax.saxutils import escape

from diagram import assets, look
from diagram.look import SUB, THEMES, TITLE, text_width

GAP_X, GAP_Y, MARGIN = 56, 48, 24
GROUP_PAD, GROUP_HEAD = 22, 30  # room from a node to its frame; room for the frame's label
LINE = 0.4  # a frame's lines, against the file's
ARROW = 0.5  # an arrow, against its file


def label_size(text):
    lines = text.split("\n")
    return max(text_width(s, look.LABEL) for s in lines) + 14, 20 + 14 * (len(lines) - 1)


def group_label_width(g):
    extra = text_width(g["type"], SUB - 1) + 8 if g.get("type") else 0
    return 24 + text_width(g["label"], TITLE - 1) + extra + 24


def group_depths(spec):
    """How many groups sit inside each group, at most, in a chain."""
    groups = spec.get("groups", [])
    sets = [set(g["nodes"]) for g in groups]
    depth = [0] * len(groups)
    for _ in groups:
        for i, s in enumerate(sets):
            # The same nodes: the group listed later is the inner one.
            inner = [depth[j] + 1 for j, o in enumerate(sets) if o < s or (o == s and j > i)]
            depth[i] = max(inner, default=0)
    return depth


def rings(spec):
    """For each group: the room from its nodes to its frame on the sides and at the bottom,
    and the room over them for its label. A group holds the frames of the groups inside it,
    and a frame with a second outline, such as frame-double-wide, needs room for both."""
    groups = spec.get("groups", [])
    sets = [set(g["nodes"]) for g in groups]
    out = [None] * len(groups)
    for i in sorted(range(len(groups)), key=lambda k: group_depths(spec)[k]):
        extra = assets.inset(groups[i].get("frame", "frame-rounded-wide")) - 10
        inner = [
            out[j]
            for j, o in enumerate(sets)
            if j != i and (o < sets[i] or (o == sets[i] and j > i))
        ]
        pad = GROUP_PAD + extra + max((r[0] for r in inner), default=0)
        head = GROUP_HEAD + extra + max((r[1] for r in inner), default=0)
        out[i] = (pad, head, extra)
    return out


def group_spans(spec):
    """For each group: its depth and the columns and rows its nodes cover."""
    where = {n["id"]: (n["col"], n["row"]) for n in spec["nodes"]}
    out = []
    for g, d in zip(spec.get("groups", []), group_depths(spec), strict=True):
        cols = [where[n][0] for n in g["nodes"]]
        rows = [where[n][1] for n in g["nodes"]]
        out.append((d, min(cols), max(cols), min(rows), max(rows)))
    return out


def gaps(order, spans, base, before, after, labels):
    """The gap after each column (or row) in `order`: room for the frames that end there
    and start next, and for labels on arrows that cross it."""
    out = {}
    for a, b in pairwise(order):
        end = max((after(d) for d, lo, hi in spans if hi == a), default=0)
        begin = max((before(d) for d, lo, hi in spans if lo == b), default=0)
        need = end + begin + 16 if end or begin else 0
        # A label sits in the middle of the gap, clear of the frames on both sides.
        label = labels.get(a, 0) + 2 * max(end, begin) if a in labels else 0
        out[a] = max(base, need, label)
    return out


def layout(spec):
    """The box of each node: its cell in the grid, and its shape's own size in that cell."""
    nodes = spec["nodes"]
    scale = look.scales(nodes)
    sizes = {n["id"]: look.size(n, scale) for n in nodes}
    column = max(w for w, _ in sizes.values())
    room = rings(spec)
    for g, (_, lo, hi, _, _), (pad, _, _) in zip(
        spec.get("groups", []), group_spans(spec), room, strict=True
    ):
        if lo == hi:  # a group in one column is as wide as its label
            column = max(column, group_label_width(g) - 2 * pad)
    where = {n["id"]: (n["col"], n["row"]) for n in nodes}
    col_labels, row_labels = {}, {}
    for e in spec.get("edges", []):
        if not e.get("label") or e.get("loop"):
            continue
        (c1, r1), (c2, r2) = where[e["from"]], where[e["to"]]
        lw, lh = label_size(e["label"])
        if r1 == r2:
            col_labels[min(c1, c2)] = max(col_labels.get(min(c1, c2), 0), lw + 28)
        elif c1 == c2:
            row_labels[min(r1, r2)] = max(row_labels.get(min(r1, r2), 0), lh + 44)
    spans = group_spans(spec)
    cols = sorted({n["col"] for n in nodes})
    rows = sorted({n["row"] for n in nodes})
    col_gap = gaps(
        cols,
        [(i, lo, hi) for i, (_, lo, hi, _, _) in enumerate(spans)],
        GAP_X,
        lambda i: room[i][0],
        lambda i: room[i][0],
        col_labels,
    )
    row_gap = gaps(
        rows,
        [(i, lo, hi) for i, (_, _, _, lo, hi) in enumerate(spans)],
        GAP_Y,
        lambda i: room[i][0] + room[i][1],
        lambda i: room[i][0],
        row_labels,
    )
    xs, x = {}, 0
    for c in cols:
        xs[c] = x
        x += column + col_gap.get(c, 0)
    heights = {}
    for n in nodes:
        heights[n["row"]] = max(heights.get(n["row"], 0), sizes[n["id"]][1])
    ys, y = {}, 0
    for r in rows:
        ys[r] = y
        y += heights[r] + row_gap.get(r, 0)
    boxes = {}
    for n in nodes:
        w, h = sizes[n["id"]]
        left = xs[n["col"]] + (column - w) / 2
        top = ys[n["row"]] + (heights[n["row"]] - h) / 2
        cell = (xs[n["col"]], ys[n["row"]], xs[n["col"]] + column, ys[n["row"]] + heights[n["row"]])
        boxes[n["id"]] = {
            "l": left,
            "t": top,
            "r": left + w,
            "b": top + h,
            "x": left + w / 2,
            "y": top + h / 2,
            "cell": cell,
        }
    return boxes


def loop_lanes(spec, boxes):
    """Give each loop its own distance from the boxes, inner loops first."""
    rows = {n["id"]: n["row"] for n in spec["nodes"]}
    cols = {n["id"]: n["col"] for n in spec["nodes"]}
    groups, room = spec.get("groups", []), rings(spec)
    lanes = {}
    for side in ("left", "right", "above", "below"):
        loops = [e for e in spec.get("edges", []) if e.get("loop") == side]
        across = side in ("left", "right")

        def span(e, across=across):
            a, b = boxes[e["from"]], boxes[e["to"]]
            return abs(a["y"] - b["y"]) if across else abs(a["x"] - b["x"])

        offset, last = 0, 0
        for e in sorted(loops, key=span):
            half = (label_size(e["label"])[0 if across else 1] / 2) if e.get("label") else 4
            offset = (half + 22) if not offset else offset + last + half + 14
            last = half
            if across:
                lo, hi = sorted((rows[e["from"]], rows[e["to"]]))
                near = [boxes[n]["cell"] for n in rows if lo <= rows[n] <= hi]
                base = min(c[0] for c in near) if side == "left" else max(c[2] for c in near)
            else:
                lo, hi = sorted((cols[e["from"]], cols[e["to"]]))
                near = [boxes[n]["cell"] for n in cols if lo <= cols[n] <= hi]
                base = min(c[1] for c in near) if side == "above" else max(c[3] for c in near)
            # Start outside any group that holds either end, so the lane clears its frame.
            held = [
                r[0] + (r[1] if side == "above" else 0)
                for g, r in zip(groups, room, strict=True)
                if e["from"] in g["nodes"] or e["to"] in g["nodes"]
            ]
            extra = max(held, default=0)
            lanes[id(e)] = (
                base - offset - extra if side in ("left", "above") else base + offset + extra
            )
    return lanes


def route(e, boxes, lanes):
    """The points of one arrow, and where its label goes."""
    a, b = boxes[e["from"]], boxes[e["to"]]
    side = e.get("loop")
    if side in ("left", "right"):
        x = lanes[id(e)]
        sa, sb = (a["l"], b["l"]) if side == "left" else (a["r"], b["r"])
        return [(sa, a["y"]), (x, a["y"]), (x, b["y"]), (sb, b["y"])], (x, (a["y"] + b["y"]) / 2)
    if side in ("above", "below"):
        y = lanes[id(e)]
        sa, sb = (a["t"], b["t"]) if side == "above" else (a["b"], b["b"])
        return [(a["x"], sa), (a["x"], y), (b["x"], y), (b["x"], sb)], ((a["x"] + b["x"]) / 2, y)
    if abs(a["y"] - b["y"]) < 1:
        sa, sb = (a["r"], b["l"]) if b["x"] > a["x"] else (a["l"], b["r"])
        return [(sa, a["y"]), (sb, b["y"])], ((sa + sb) / 2, a["y"])
    down = b["y"] > a["y"]
    if abs(a["x"] - b["x"]) < 1:
        sa, sb = (a["b"], b["t"]) if down else (a["t"], b["b"])
        return [(a["x"], sa), (b["x"], sb)], (a["x"], (sa + sb) / 2)
    kind = e.get("route", "vhv")
    right = b["x"] > a["x"]
    if kind == "vh":
        sa = a["b"] if down else a["t"]
        sb = b["l"] if right else b["r"]
        return [(a["x"], sa), (a["x"], b["y"]), (sb, b["y"])], (a["x"], (sa + b["y"]) / 2)
    if kind == "hv":
        sa = a["r"] if right else a["l"]
        sb = b["t"] if down else b["b"]
        return [(sa, a["y"]), (b["x"], a["y"]), (b["x"], sb)], ((sa + b["x"]) / 2, a["y"])
    sa, sb = (a["b"], b["t"]) if down else (a["t"], b["b"])
    mid = (a["cell"][3] + b["cell"][1]) / 2 if down else (a["cell"][1] + b["cell"][3]) / 2
    pts = [(a["x"], sa), (a["x"], mid), (b["x"], mid), (b["x"], sb)]
    return pts, (b["x"], (mid + sb) / 2)


def draw_groups(spec, boxes, t, seen):
    """The frames of the groups, inner ones last, and their labels."""
    frames, words = [], []
    groups = spec.get("groups", [])
    depth = group_depths(spec)
    room = rings(spec)
    for i in sorted(range(len(groups)), key=lambda k: -depth[k]):
        g = groups[i]
        inside = [boxes[n]["cell"] for n in g["nodes"]]
        pad, head, extra = room[i]
        lft = min(c[0] for c in inside) - pad
        top = min(c[1] for c in inside) - pad - head
        r = max(c[2] for c in inside) + pad
        bottom = max(c[3] for c in inside) + pad
        seen += [(lft, top), (r, bottom)]
        color = assets.color_of(g.get("color") or look.KINDS[g.get("kind", "neutral")])
        # The frame file draws its line 10 units in from its edge.
        frames.append(
            assets.frame(
                g.get("frame", "frame-rounded-wide"),
                lft - 4,
                top - 4,
                r - lft + 8,
                bottom - top + 8,
                color,
                g.get("animation", "default"),
                LINE,
            )
        )
        x, y = lft + 20 + extra, top + 24 + extra  # inside the innermost outline
        words.append(
            f'<text x="{x:.1f}" y="{y:.1f}" font-size="{TITLE - 1}" font-weight="700" '
            f'fill="{t["text"]}">{escape(g["label"])}</text>'
        )
        if g.get("type"):
            x += text_width(g["label"], TITLE - 1) + 8
            words.append(
                f'<text x="{x:.1f}" y="{y:.1f}" font-size="{SUB - 1}" fill="{t["sub"]}">'
                f"{escape(g['type'])}</text>"
            )
    return frames, words


def check(spec):
    """Stop with a plain message when a spec cannot be drawn."""
    for key in ("title", "desc"):
        if not spec.get(key):
            raise ValueError(f"the diagram needs a '{key}'")
    if not spec.get("nodes"):
        raise ValueError("the diagram has no nodes")
    ids = [n["id"] for n in spec["nodes"]]
    if len(ids) != len(set(ids)):
        raise ValueError("two nodes share an id")
    ids = set(ids)
    for n in spec["nodes"]:
        look.check(n, f"node '{n['id']}'")
    for e in spec.get("edges", []):
        for end in ("from", "to"):
            if e[end] not in ids:
                raise ValueError(f"an arrow {end} '{e[end]}', which is not a node")
        if e.get("tone") not in (None, *look.TONES):
            raise ValueError(f"an arrow's tone must be one of {', '.join(look.TONES)}")
        for end in ("end", "start"):
            if e.get(end) and e[end] not in assets.ENDS:
                raise ValueError(f"an arrow's {end} is one of {', '.join(assets.ENDS)}")
    for g in spec.get("groups", []):
        if g.get("frame") and g["frame"] not in assets.frames():
            raise ValueError(
                f"group '{g.get('label')}': the frame is one of {', '.join(assets.frames())}"
            )
        if g.get("color"):
            assets.color_of(g["color"])
        if not g.get("nodes") or set(g["nodes"]) - ids:
            raise ValueError(f"group '{g.get('label')}' names nodes that do not exist")


def draw(spec, theme):
    check(spec)
    names = {k: v.upper() for k, v in (spec.get("names") or {}).items()}
    nodes = [
        dict(n, kind_name=names[n["kind"]]) if n.get("kind") in names else n for n in spec["nodes"]
    ]
    spec = dict(spec, nodes=nodes)
    t = THEMES[theme]
    boxes = layout(spec)
    lanes = loop_lanes(spec, boxes)
    seen = []
    for bx in boxes.values():
        seen += [bx["cell"][:2], bx["cell"][2:]]
    frames, group_words = draw_groups(spec, boxes, t, seen)

    by_id = {n["id"]: n for n in nodes}
    arrows, labels = [], []
    for e in spec.get("edges", []):
        pts, mid = route(e, boxes, lanes)
        seen += pts
        color = (
            assets.color_of(look.TONES[e["tone"]])
            if e.get("tone")
            else look.accent(by_id[e["from"]])
        )
        arrows.append(
            assets.connector(pts, color, e.get("end", "straight-pulse"), e.get("start"), ARROW)
        )
        if e.get("label"):
            out, (w, h) = look.label(e["label"], *mid, t)
            seen += [(mid[0] - w / 2, mid[1] - h / 2), (mid[0] + w / 2, mid[1] + h / 2)]
            labels += out

    body = []
    for n in nodes:
        bx = boxes[n["id"]]
        body += look.node(n, (bx["l"], bx["t"], bx["r"], bx["b"]), t)
    if spec.get("heading"):
        hx, hy = min(p[0] for p in seen), min(p[1] for p in seen) - 16
        seen += [(hx, hy - 14), (hx + text_width(spec["heading"], 16), hy)]
        labels.append(
            f'<text x="{hx:.1f}" y="{hy:.1f}" font-size="16" font-weight="700" '
            f'fill="{t["text"]}">{escape(spec["heading"])}</text>'
        )
    x0 = min(p[0] for p in seen) - MARGIN
    y0 = min(p[1] for p in seen) - MARGIN
    x1 = max(p[0] for p in seen) + MARGIN
    y1 = max(p[1] for p in seen) + MARGIN
    return look.page(
        spec, theme, x0, y0, x1 - x0, y1 - y0, frames + arrows + body + group_words + labels
    )
