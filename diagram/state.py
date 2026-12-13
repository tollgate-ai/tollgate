"""Draw a UML state machine as SVG, in a light and a dark theme, from the files of diagram/assets.

    from diagram import draw
    svg = draw(spec, "light")   # or "dark"

A spec is a dict, often read from JSON:

    {"type": "state",
     "title": "Short name of the diagram",
     "desc": "What it shows, in one or two sentences, for a screen reader.",
     "names": {"server": "Your machine"},
     "states": [{"id": "start", "initial": true, "col": 0, "row": 0},
                {"id": "a", "text": "Title\\nOne line under it", "col": 1, "row": 0,
                 "kind": "you" | "ai" | "server" | "check" | "advisor",
                 "color": "blue", "icon": "clipboard", "animation": "default",
                 "parent": "p"},
                {"id": "p", "text": "Title\\nOne line under it", "col": 2, "row": 0,
                 "kind": "ai"},
                {"id": "done", "final": true, "col": 3, "row": 0}],
     "transitions": [{"from": "start", "to": "a"},
                     {"from": "a", "to": "b", "event": "plan approved",
                      "guard": "no question is open", "tone": "pass" | "fail",
                      "loop": "left" | "right" | "above" | "below",
                      "route": "vhv" | "vh" | "hv", "shift": 12}]}

The design follows UML, drawn with the files of the asset pack:
- A state is the "state" file: a box with round corners and a band at the top.
  The icon and the title sit in the band; the small label and at most two short
  lines sit under it. "kind" says who acts in that state. It sets the accent,
  the icon, and the small label (YOU, AI, SERVER, CHECK, ADVISOR). "names"
  renames those labels for the whole diagram, such as {"server": "Your
  machine"}. "color" sets the accent by name, "icon" picks another icon from
  the assets, and "animation" works as in a flow.
- "initial": true is where the machine starts: the "initial-state" file, a
  filled dot. There is at most one in the top level and one in each state with
  children. "final": true is where it ends: the "final-state" file, a ring with
  a dot inside. Neither has a text.
- States sit on a grid of columns and rows. All states share one width. Each
  column is as wide as its widest state, and each row as tall as its tallest.
- "parent" puts a state inside another one, one level deep. The outer state is
  the frame "frame-rounded-wide" with its title at the top, and its children sit inside
  on their own grid of "col" and "row". The outer state starts at the left edge
  of its own column and reaches right as far as it needs: keep the cells it
  covers empty. A transition may start or end at the outer box or at a child.
- A transition is an arrow with a label: the event, then the guard in square
  brackets, as in "plan approved [no question is open]". Both are optional.
  An arrow is the "straight-pulse" connector, in the accent of the state it
  leaves. "tone" gives an arrow that passes the cyan accent, one that fails the pink.
- An arrow between two states that face each other is straight. Otherwise it
  bends at right angles with round corners: "route" picks the bends. "vhv" (the
  default) goes down, across, down; "vh" goes up or down, then across; "hv"
  goes across, then up or down.
- "loop" sends an arrow out to one side in its own lane, for an arrow that goes
  back. When "from" and "to" are the same state, it is a self-transition: a
  small loop on that side of the state ("above" by default).
- "shift" moves the ends of an arrow along the sides of the boxes, in pixels,
  so two arrows can share a side. One number moves the whole arrow; a pair
  [from, to] moves the first leg and the last leg on their own. Two straight
  arrows that go both ways between two states take a shift each, such as -12
  and 12, and their labels then sit beside them.
- The arrows run their dash all the time. The states run their file's dash one
  after another. With "reduce motion" set, nothing moves.

The output is plain SVG: real text, a viewBox, role="img" with a title and a
description named by aria-labelledby, no scripts, and no external files.
"""

from xml.sax.saxutils import escape

from diagram import assets, look
from diagram.look import EYEBROW, ICON, KIND_NAMES, LABEL, SUB, THEMES, TITLE, text_width

GAP_X, GAP_Y = 56, 48
PAD = 20  # room inside a state with children, around them
MARGIN = 24
PSEUDO = 24  # the width of the drawing of an initial or a final state on the page
# The files of the initial and final states, and the width of their drawing in the file.
PSEUDO_FILE = {"initial": ("initial-state", 48 + 3), "final": ("final-state", 68 + 3)}
PAD_X, PAD_Y = 14, 12  # room inside a state with children, round its words
# The UML state file: its name compartment runs from y=10 to its line at y=43, and its
# body from there to y=118, between x=16 and x=176.
BAND, BODY, SIDE = (10, 43), (43, 118), (16, 176)
PARENT = "frame-rounded-wide"
ARROW = 0.5
LOOP, LOOP_HALF = 26, 14  # how far a self-transition reaches out, and half its width
SIDES = ("left", "right", "above", "below")
ROUTES = ("vhv", "vh", "hv")


def pseudo(s):
    return "initial" if s.get("initial") else "final" if s.get("final") else None


def label_of(tr):
    guard = f"[{tr['guard']}]" if tr.get("guard") else ""
    return " ".join(p for p in (tr.get("event", ""), guard) if p)


def label_size(text):
    return text_width(text, LABEL) + 14, 20


def shifts(tr):
    s = tr.get("shift", 0)
    return (s[0], s[1]) if isinstance(s, list) else (s, s)


def eyebrow(s, names):
    kind = s.get("kind")
    return names.get(kind) or KIND_NAMES.get(kind, "")


def content_size(s, names):
    """The words of a state with children: the icon row, the title, and the lines under it."""
    title, *sub = s["text"].split("\n")
    brow = eyebrow(s, names)
    head = ICON + (8 + text_width(brow, EYEBROW, 1.2) if brow else 0)
    w = max(head, text_width(title, TITLE), *(text_width(x, SUB) for x in sub))
    return w, ICON + 9 + 16 + 17 * len(sub)


def state_scale(leaves, names):
    """The one scale of the state file at which every state's words fit it: the icon and the
    title in its name compartment, the small label and the lines in its body."""
    scale = 0.8
    room = SIDE[1] - SIDE[0] - 16
    for s in leaves:
        title, *sub = s["text"].split("\n")
        wide = max(
            ICON + 6 + text_width(title, TITLE),
            text_width(eyebrow(s, names), EYEBROW, 1.2),
            *(text_width(x, SUB) for x in sub),
        )
        tall = 16 + 17 * len(sub) + 10
        scale = max(scale, wide / room, 28 / (BAND[1] - BAND[0]), tall / (BODY[1] - BODY[0]))
    return scale


def box(lft, t, w, h):
    return {"l": lft, "t": t, "r": lft + w, "b": t + h, "x": lft + w / 2, "y": t + h / 2}


def moved(b, dx, dy):
    return box(b["l"] + dx, b["t"] + dy, b["r"] - b["l"], b["b"] - b["t"])


# Layout.


def grid(members, sizes, trs, parents):
    """Place the states of one level on their grid, in their own units."""
    ids = {s["id"] for s in members}
    where = {s["id"]: (s["col"], s["row"]) for s in members}
    cols = sorted({c for c, _ in where.values()})
    rows = sorted({r for _, r in where.values()})
    colw = {}
    for c in cols:
        plain = [sizes[s["id"]][0] for s in members if s["col"] == c and s["id"] not in parents]
        colw[c] = max(plain or [sizes[s["id"]][0] for s in members if s["col"] == c])
    leaf_h = {}
    for s in members:
        if not pseudo(s) and s["id"] not in parents:
            leaf_h[s["row"]] = max(leaf_h.get(s["row"], 0), sizes[s["id"]][1])
    rowh = {r: max(sizes[s["id"]][1] for s in members if s["row"] == r) for r in rows}
    # The gaps grow for the labels and the self-transitions that sit in them.
    col_need, row_need = {}, {}

    def need(d, k, v):
        if k is not None:
            d[k] = max(d.get(k, 0), v)

    def before(order, k):
        i = order.index(k)
        return order[i - 1] if i else None

    for tr in trs:
        a, b = tr["from"], tr["to"]
        if a not in ids or b not in ids:
            continue
        text = label_of(tr)
        lw, lh = label_size(text) if text else (0, 0)
        (c1, r1), (c2, r2) = where[a], where[b]
        if a == b:
            side = tr.get("loop", "above")
            tall, wide = LOOP + lh + 24, LOOP + lw + 20
            if side == "above":
                need(row_need, before(rows, r1), tall)
            elif side == "below":
                need(row_need, r1, tall)
            elif side == "left":
                need(col_need, before(cols, c1), wide)
            else:
                need(col_need, c1, wide)
        elif text and not tr.get("loop"):
            if r1 == r2:
                need(col_need, min(c1, c2), lw + 28)
            else:
                need(row_need, min(r1, r2), lh + 44)
    xs, x = {}, 0
    for c in cols:
        xs[c] = x
        x += colw[c] + max(GAP_X, col_need.get(c, 0))
    ys, y = {}, 0
    for r in rows:
        ys[r] = y
        y += rowh[r] + max(GAP_Y, row_need.get(r, 0))
    boxes = {}
    for s in members:
        c, r = s["col"], s["row"]
        w, h = sizes[s["id"]]
        if not pseudo(s) and s["id"] not in parents:
            h = leaf_h[r]
        left = xs[c] if s["id"] in parents else xs[c] + (colw[c] - w) / 2
        boxes[s["id"]] = box(left, ys[r] + (rowh[r] - h) / 2, w, h)
    return boxes


def layout(spec, names):
    """Every state's box. The children of a state are placed first, so their
    parent knows its size, then moved inside it."""
    states = spec["states"]
    trs = spec.get("transitions", [])
    by_id = {s["id"]: s for s in states}
    parents = list(dict.fromkeys(s["parent"] for s in states if s.get("parent")))
    leaves = [s for s in states if not pseudo(s) and s["id"] not in parents]
    sw, sh = assets.size("state")
    scale = state_scale(leaves, names)
    sizes = {}
    for s in states:
        if pseudo(s):
            sizes[s["id"]] = (PSEUDO, PSEUDO)
        elif s["id"] not in parents:
            sizes[s["id"]] = (sw * scale, sh * scale)
    inner = {}
    for p in parents:
        kids = [s for s in states if s.get("parent") == p]
        local = grid(kids, sizes, trs, set())
        seen = extent(
            spec,
            local,
            [i for i, tr in enumerate(trs) if tr["from"] in local and tr["to"] in local],
        )
        x0, y0 = min(q[0] for q in seen), min(q[1] for q in seen)
        x1, y1 = max(q[0] for q in seen), max(q[1] for q in seen)
        cw, ch = content_size(by_id[p], names)
        band = ch + 2 * PAD_Y
        w = max(x1 - x0 + 2 * PAD, cw + 2 * PAD_X)
        dx, dy = (w - (x1 - x0)) / 2 - x0, band + PAD - y0
        inner[p] = ({k: moved(b, dx, dy) for k, b in local.items()}, band)
        sizes[p] = (w, band + y1 - y0 + 2 * PAD)
    boxes = grid([s for s in states if not s.get("parent")], sizes, trs, set(parents))
    for p, (local, band) in inner.items():
        boxes[p]["band"] = band
        for k, b in local.items():
            boxes[k] = moved(b, boxes[p]["l"], boxes[p]["t"])
    return boxes


def extent(spec, boxes, which):
    """The corners of the boxes, and every point and label of the arrows named."""
    seen = []
    for b in boxes.values():
        seen += [(b["l"], b["t"]), (b["r"], b["b"])]
    trs = spec.get("transitions", [])
    lanes = loop_lanes(spec, boxes, which)
    for i in which:
        pts, mid = route(trs[i], boxes, lanes.get(i))
        seen += pts
        text = label_of(trs[i])
        if text and mid:
            w, h = label_size(text)
            seen += [(mid[0] - w / 2, mid[1] - h / 2), (mid[0] + w / 2, mid[1] + h / 2)]
    return seen


def loop_lanes(spec, boxes, which):
    """Give each loop between two states its own distance from the boxes beside
    it, inner loops first. Only states on the same level count."""
    trs = spec.get("transitions", [])
    parent = {s["id"]: s.get("parent") for s in spec["states"]}
    lanes = {}
    for level in {parent[trs[i]["from"]] for i in which}:
        mates = [k for k in boxes if parent.get(k) == level]
        for side in SIDES:
            across = side in ("left", "right")
            loops = [
                i
                for i in which
                if trs[i].get("loop") == side
                and trs[i]["from"] != trs[i]["to"]
                and parent[trs[i]["from"]] == level
            ]

            def span(i, across=across):
                a, b = boxes[trs[i]["from"]], boxes[trs[i]["to"]]
                return abs(a["y"] - b["y"]) if across else abs(a["x"] - b["x"])

            offset, last = 0, 0
            for i in sorted(loops, key=span):
                text = label_of(trs[i])
                half = label_size(text)[0 if across else 1] / 2 if text else 4
                offset = half + 22 if not offset else offset + last + half + 14
                last = half
                a, b = boxes[trs[i]["from"]], boxes[trs[i]["to"]]
                if across:
                    lo, hi = sorted((a["y"], b["y"]))
                    near = [boxes[k] for k in mates if boxes[k]["b"] >= lo and boxes[k]["t"] <= hi]
                    base = (
                        min(n["l"] for n in near) if side == "left" else max(n["r"] for n in near)
                    )
                else:
                    lo, hi = sorted((a["x"], b["x"]))
                    near = [boxes[k] for k in mates if boxes[k]["r"] >= lo and boxes[k]["l"] <= hi]
                    base = (
                        min(n["t"] for n in near) if side == "above" else max(n["b"] for n in near)
                    )
                lanes[i] = base - offset if side in ("left", "above") else base + offset
    return lanes


def route(tr, boxes, lane):
    """The points of one arrow, and the center of its label."""
    a, b = boxes[tr["from"]], boxes[tr["to"]]
    side = tr.get("loop")
    sf, st = shifts(tr)
    text = label_of(tr)
    lw, lh = label_size(text) if text else (0, 0)
    if tr["from"] == tr["to"]:
        side = side or "above"
        d, x, y = LOOP_HALF, a["x"] + sf, a["y"] + sf
        if side == "above":
            pts = [(x - d, a["t"]), (x - d, a["t"] - LOOP), (x + d, a["t"] - LOOP), (x + d, a["t"])]
            return pts, (x, a["t"] - LOOP - 4 - lh / 2)
        if side == "below":
            pts = [(x + d, a["b"]), (x + d, a["b"] + LOOP), (x - d, a["b"] + LOOP), (x - d, a["b"])]
            return pts, (x, a["b"] + LOOP + 4 + lh / 2)
        if side == "left":
            pts = [(a["l"], y + d), (a["l"] - LOOP, y + d), (a["l"] - LOOP, y - d), (a["l"], y - d)]
            return pts, (a["l"] - LOOP - 6 - lw / 2, y)
        pts = [(a["r"], y - d), (a["r"] + LOOP, y - d), (a["r"] + LOOP, y + d), (a["r"], y + d)]
        return pts, (a["r"] + LOOP + 6 + lw / 2, y)
    if side in ("left", "right"):
        sa, sb = (a["l"], b["l"]) if side == "left" else (a["r"], b["r"])
        pts = [(sa, a["y"] + sf), (lane, a["y"] + sf), (lane, b["y"] + st), (sb, b["y"] + st)]
        return pts, (lane, (a["y"] + b["y"]) / 2)
    if side in ("above", "below"):
        sa, sb = (a["t"], b["t"]) if side == "above" else (a["b"], b["b"])
        pts = [(a["x"] + sf, sa), (a["x"] + sf, lane), (b["x"] + st, lane), (b["x"] + st, sb)]
        return pts, ((a["x"] + b["x"]) / 2, lane)
    # Straight, when the two boxes face each other: level with the smaller one.
    apart_x = a["r"] <= b["l"] or b["r"] <= a["l"]
    apart_y = a["b"] <= b["t"] or b["b"] <= a["t"]
    small, big = sorted((a, b), key=lambda q: q["b"] - q["t"])
    if apart_x and big["t"] + 12 <= small["y"] <= big["b"] - 12:
        y = small["y"] + sf
        sa, sb = (a["r"], b["l"]) if b["x"] > a["x"] else (a["l"], b["r"])
        cy = y if not sf else y - 4 - lh / 2 if sf < 0 else y + 4 + lh / 2
        return [(sa, y), (sb, y)], ((sa + sb) / 2, cy)
    small, big = sorted((a, b), key=lambda q: q["r"] - q["l"])
    if apart_y and big["l"] + 16 <= small["x"] <= big["r"] - 16:
        x = small["x"] + sf
        sa, sb = (a["b"], b["t"]) if b["y"] > a["y"] else (a["t"], b["b"])
        cx = x if not sf else x - 6 - lw / 2 if sf < 0 else x + 6 + lw / 2
        return [(x, sa), (x, sb)], (cx, (sa + sb) / 2)
    down, right = b["y"] > a["y"], b["x"] > a["x"]
    kind = tr.get("route", "vhv")
    if kind == "vh":
        sa, sb = a["b"] if down else a["t"], b["l"] if right else b["r"]
        pts = [(a["x"] + sf, sa), (a["x"] + sf, b["y"] + st), (sb, b["y"] + st)]
        return pts, (a["x"] + sf, (sa + b["y"]) / 2)
    if kind == "hv":
        sa, sb = a["r"] if right else a["l"], b["t"] if down else b["b"]
        pts = [(sa, a["y"] + sf), (b["x"] + st, a["y"] + sf), (b["x"] + st, sb)]
        return pts, (b["x"] + st, (a["y"] + sf + sb) / 2)
    sa, sb = (a["b"], b["t"]) if down else (a["t"], b["b"])
    mid = (sa + sb) / 2
    pts = [(a["x"] + sf, sa), (a["x"] + sf, mid), (b["x"] + st, mid), (b["x"] + st, sb)]
    return pts, ((a["x"] + sf + b["x"] + st) / 2, mid)


# Drawing.


def draw_state(s, bx, t, names):
    """A state: the initial-state or final-state file for a pseudo state, the state file
    for a state, and a frame for a state with children."""
    lft, top, r, b = bx["l"], bx["t"], bx["r"], bx["b"]
    color = look.accent(s)
    kind = pseudo(s)
    if kind:
        name, art = PSEUDO_FILE[kind]
        w = (r - lft) * assets.size(name)[0] / art  # the drawing fills the box; the file is wider
        cx, cy = (lft + r) / 2, (top + b) / 2
        return [assets.place(name, cx - w / 2, cy - w / 2, w, color, s.get("animation", "default"))]
    title, *sub = s["text"].split("\n")
    icon = s.get("icon") or look.FOR_KIND.get(s.get("kind"), "file")
    brow = eyebrow(s, names)
    if "band" in bx:
        out = [assets.frame(PARENT, lft - 4, top - 4, r - lft + 8, b - top + 8, color, line=0.4)]
        node = dict(s, tag=brow) if brow else dict(s)
        node.pop("kind", None)
        return out + look.words(
            node, lft + PAD_X, top + PAD_Y, t, anchor="start", icon=icon, color=color
        )
    scale = (r - lft) / assets.size("state")[0]
    out = [assets.place("state", lft, top, r - lft, color, s.get("animation", "default"))]
    head = text_width(title, TITLE) + ICON + 6
    hx, hy = (lft + r) / 2 - head / 2, top + scale * sum(BAND) / 2
    out.append(look.glyph(icon, hx, hy - ICON / 2, ICON, color, s.get("animation", "default")))
    out.append(
        f'<text x="{hx + ICON + 6:.1f}" y="{hy + 5:.1f}" font-size="{TITLE}" font-weight="700" '
        f'fill="{t["text"]}">{escape(title)}</text>'
    )
    y = top + scale * BODY[0] + 8
    lines = ([(brow, EYEBROW, ' font-weight="700" letter-spacing="1.2"')] if brow else []) + [
        (line, SUB, "") for line in sub
    ]
    for j, (line, size, extra) in enumerate(lines):
        out.append(
            f'<text x="{(lft + r) / 2:.1f}" y="{y + 14 + 17 * j:.1f}" text-anchor="middle" '
            f'font-size="{size}"{extra} fill="{t["sub"]}">{escape(line)}</text>'
        )
    return out


def whole(v):
    return isinstance(v, int) and not isinstance(v, bool)


def number(v):
    return isinstance(v, int | float) and not isinstance(v, bool)


def check_types(spec):
    """Every part of the spec has the type the drawing needs, or a plain message
    says which one does not. A wrong type must not reach the drawing as a crash.
    The error is a ValueError, as for any other bad spec: callers catch that one."""
    if not isinstance(spec, dict):
        raise ValueError("the spec must be an object")  # noqa: TRY004
    for key in ("title", "desc"):
        if not isinstance(spec.get(key, ""), str):
            raise ValueError(f"the diagram's '{key}' must be text")  # noqa: TRY004
    names = spec.get("names", {})
    if not isinstance(names, dict) or not all(isinstance(v, str) for v in names.values()):
        raise ValueError(
            '\'names\' must be an object of kind: label, such as {"server": "Your machine"}'
        )
    states = spec.get("states", [])
    if not isinstance(states, list) or not all(isinstance(x, dict) for x in states):
        raise ValueError("'states' must be a list of objects")
    for st in states:
        sid = st.get("id")
        if not isinstance(sid, str):
            raise ValueError("every state needs an 'id' that is text")  # noqa: TRY004
        if not whole(st.get("col")) or not whole(st.get("row")):
            raise ValueError(f"state '{sid}' needs a whole number for 'col' and 'row'")
        for key in ("text", "kind", "icon", "parent"):
            if key in st and not isinstance(st[key], str):
                raise ValueError(f"state '{sid}': '{key}' must be text")
        for key in ("initial", "final"):
            if key in st and not isinstance(st[key], bool):
                raise ValueError(f"state '{sid}': '{key}' must be true or false")
    trs = spec.get("transitions", [])
    if not isinstance(trs, list) or not all(isinstance(x, dict) for x in trs):
        raise ValueError("'transitions' must be a list of objects")
    for tr in trs:
        for key in ("from", "to", "event", "guard", "tone", "loop", "route"):
            if key in tr and not isinstance(tr[key], str):
                raise ValueError(f"a transition's '{key}' must be text")
        shift = tr.get("shift", 0)
        if not (
            number(shift)
            or (isinstance(shift, list) and len(shift) == 2 and all(number(v) for v in shift))
        ):
            raise ValueError("a transition's shift is a number, or a pair [from, to]")


def check(spec):
    """Stop with a plain message when a spec cannot be drawn."""
    check_types(spec)
    for key in ("title", "desc"):
        if not spec.get(key):
            raise ValueError(f"the diagram needs a '{key}'")
    states = spec.get("states")
    if not states:
        raise ValueError("the state machine has no states")
    seen = set()
    for s in states:
        if not s["id"]:
            raise ValueError("every state needs an 'id'")
        if s["id"] in seen:
            raise ValueError(f"two states share the id '{s['id']}'")
        seen.add(s["id"])
    by_id = {s["id"]: s for s in states}
    kinds = set(look.KINDS)
    for s in states:
        sid = s["id"]
        if s.get("initial") and s.get("final"):
            raise ValueError(f"state '{sid}' cannot be both initial and final")
        if not pseudo(s) and not s.get("text"):
            raise ValueError(f"state '{sid}' needs a 'text'")
        if s.get("kind", "neutral") not in kinds:
            raise ValueError(f"state '{sid}': kind must be one of {', '.join(sorted(kinds))}")
        if s.get("icon"):
            assets.size(s["icon"])
        if s.get("color"):
            assets.color_of(s["color"])
        p = s.get("parent")
        if p is None:
            continue
        if p not in by_id:
            raise ValueError(f"state '{sid}' is inside '{p}', which is not a state")
        if p == sid:
            raise ValueError(f"state '{sid}' cannot be inside itself")
        if by_id[p].get("parent"):
            raise ValueError(
                f"state '{sid}' is inside '{p}', which is inside "
                f"'{by_id[p]['parent']}': nest states one level deep only"
            )
        if pseudo(by_id[p]):
            raise ValueError(
                f"state '{sid}' is inside '{p}', an {pseudo(by_id[p])} state, "
                "which cannot hold states"
            )
    cells, starts = {}, {}
    for s in states:
        level = s.get("parent")
        where = (level, s["col"], s["row"])
        if where in cells:
            raise ValueError(
                f"states '{cells[where]}' and '{s['id']}' share col {s['col']}, row {s['row']}"
            )
        cells[where] = s["id"]
        if s.get("initial"):
            if level in starts:
                place = f"inside '{level}'" if level else "at the top level"
                raise ValueError(
                    f"two initial states {place}: '{starts[level]}' and '{s['id']}'; keep one"
                )
            starts[level] = s["id"]
    for tr in spec.get("transitions", []):
        for end in ("from", "to"):
            if tr.get(end) not in by_id:
                raise ValueError(f"a transition {end} '{tr.get(end)}', which is not a state")
        if by_id[tr["to"]].get("initial"):
            raise ValueError(f"a transition goes into the initial state '{tr['to']}'")
        if by_id[tr["from"]].get("final"):
            raise ValueError(f"a transition leaves the final state '{tr['from']}'")
        if tr.get("tone") not in (None, *look.TONES):
            raise ValueError(f"a transition's tone must be one of {', '.join(look.TONES)}")
        if tr.get("loop") not in (None, *SIDES):
            raise ValueError(f"a transition's loop must be one of {', '.join(SIDES)}")
        if tr.get("route") not in (None, *ROUTES):
            raise ValueError(f"a transition's route must be one of {', '.join(ROUTES)}")


def draw(spec, theme):
    check(spec)
    t = THEMES[theme]
    names = {k: v.upper() for k, v in (spec.get("names") or {}).items()}
    boxes = layout(spec, names)
    trs = spec.get("transitions", [])
    lanes = loop_lanes(spec, boxes, range(len(trs)))
    by_id = {s["id"]: s for s in spec["states"]}
    seen = []
    for bx in boxes.values():
        seen += [(bx["l"], bx["t"]), (bx["r"], bx["b"])]

    arrows, labels = [], []
    for i, tr in enumerate(trs):
        pts, mid = route(tr, boxes, lanes.get(i))
        seen += pts
        if tr.get("tone"):
            color = assets.color_of(look.TONES[tr["tone"]])
        else:
            color = look.accent(by_id[tr["from"]])
        arrows.append(assets.connector(pts, color, "straight-pulse", None, ARROW))
        text = label_of(tr)
        if text:
            out, (w, h) = look.label(text, *mid, t)
            seen += [(mid[0] - w / 2, mid[1] - h / 2), (mid[0] + w / 2, mid[1] + h / 2)]
            labels += out

    # Outer states first, so their children and arrows sit on top of them.
    order = sorted(spec["states"], key=lambda s: "band" not in boxes[s["id"]])
    outer = [
        p
        for s in order
        if "band" in boxes[s["id"]]
        for p in draw_state(s, boxes[s["id"]], t, names)
    ]
    body = [
        p
        for s in order
        if "band" not in boxes[s["id"]]
        for p in draw_state(s, boxes[s["id"]], t, names)
    ]
    x0 = min(p[0] for p in seen) - MARGIN
    y0 = min(p[1] for p in seen) - MARGIN
    x1 = max(p[0] for p in seen) + MARGIN
    y1 = max(p[1] for p in seen) + MARGIN
    return look.page(spec, theme, x0, y0, x1 - x0, y1 - y0, outer + arrows + body + labels)
