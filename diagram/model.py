"""Draw a UML class diagram or an entity relationship (ER) diagram as SVG, in a
light and a dark theme, from the files of diagram/assets only.

    from diagram import draw
    svg = draw(spec, "light")   # or "dark"

A class diagram is a dict, often read from JSON:

    {"type": "class",
     "title": "Short name of the diagram",
     "desc": "What it shows, in one or two sentences, for a screen reader.",
     "names": {"server": "The store"},
     "classes": [{"id": "plan", "name": "Plan", "col": 0, "row": 0,
                  "stereotype": "dataclass", "abstract": false,
                  "fields": ["id: str", "tickets: list"],
                  "methods": ["parse(text) Plan"],
                  "kind": "you" | "ai" | "server" | "check" | "advisor",
                  "color": "blue" | "purple" | "cyan" | "orange" | "pink",
                  "icon": "clipboard", "animation": "default"}],
     "relations": [{"from": "plan", "to": "ticket",
                    "type": "inherits" | "implements" | "owns" | "composition" |
                            "has" | "aggregation" | "association" | "uses" | "dependency",
                    "ends": ["1", "1..*"], "roles": ["", "tickets"],
                    "label": "lists", "arrow": true,
                    "loop": "left" | "right" | "above" | "below",
                    "route": "vhv" | "vh" | "hv", "shift": 12}]}

An ER diagram:

    {"type": "er",
     "title": "...", "desc": "...", "names": {"server": "The store"},
     "tables": [{"id": "lock", "name": "locks", "col": 0, "row": 0,
                 "kind": "server", "icon": "lock",
                 "columns": [{"name": "ticket", "type": "text", "key": "pk" | "fk" | "pk fk"},
                             {"name": "commit", "type": "commit"}]}],
     "relations": [{"from": "pass", "to": "lock",
                    "ends": ["zero or many", "exactly one"],
                    "label": "made under",
                    "loop": "...", "route": "...", "shift": 12}]}

The design follows UML, drawn with the files of the asset pack:
- "kind" sets a box's accent, its icon, and the small label over its name (YOU,
  AI, SERVER, CHECK, ADVISOR); "names" renames those labels for the whole
  diagram. "color" sets the accent by name instead. "icon" picks another icon
  from the pack: run `python3 -m diagram assets` for the names.
- A class is the "class" file: a box in three compartments, for its name, its
  fields, and its methods. Each compartment grows to fit its lines, and the
  file keeps its corners and its line width. A class with no "fields" or no
  "methods" shows that compartment empty. "stereotype" goes over the name in
  guillemets, such as «interface». "abstract": true sets the name in italics.
- A table is the "entity" file: a band for its name, then one row for each
  column, with PK or FK in the key column on the left and the type on the right.
  The bands and the key column grow to fit, and the file keeps its line width.
- Boxes sit on a grid of columns and rows. The boxes of a column share its
  width, and each row is as tall as its tallest box.
- A relation is a line between two boxes, made of the parts of a UML relation
  file: straight when the boxes face each other, otherwise it bends at right
  angles with round corners. "route", "loop", and "shift" work as in a state
  machine (diagram/state.py). A relation from a box to itself is a small loop.
  "label" sits in the middle of the line.
- Read a class relation as a sentence, "from" first: a circle inherits a
  shape, a canvas owns its layers. The files:
  inherits      "inheritance": a hollow triangle at "to" (the parent)
  implements    "realization": a dashed line, a hollow triangle at "to"
  owns          "composition": a filled diamond at "from" (the whole)
  has           "aggregation": a hollow diamond at "from" (the whole)
  association   "association": no end; "arrow": true uses "directed", an
                open arrow at "to"
  uses          "dependency": a dashed line, an open arrow at "to"
  "ends" puts the multiplicity by each end, such as ["1", "0..*"], and
  "roles" a role name before it, such as ["", "layers"]. Either may be "".
- An ER relation has a crow's foot end at each box, from the files "one",
  "zero-or-one", "one-or-many", and "zero-or-many". "ends" names them, the end
  at "from" first: "exactly one" (two bars), "zero or one" (a ring and a bar),
  "one or many" (a bar and a crow's foot), "zero or many" (a ring and a crow's
  foot). "one" and "many" are short for "exactly one" and "zero or many".
- The lines run their dash. The boxes run their file's dash, one after another.

The output is plain SVG: real text, a viewBox, role="img" with a title and a
description named by aria-labelledby, no scripts, and no external files.
"""

from xml.sax.saxutils import escape

from diagram import assets, look, state
from diagram.look import EYEBROW, ICON, LABEL, SUB, THEMES, TITLE, text_width

MARGIN = 24
PAD_X, PAD_Y = 14, 10
GAP_X, GAP_Y = 72, 64
MIN_W = 150
PITCH = 17  # a field, a method, or a column
END_GAP = 6  # from a box's side to the words by an end
SELF, SELF_HALF = 44, 30  # a relation to its own box: how far out, half its width
ARROW = 0.5  # the size of a relation file on the page
BOX = "class"
RECT = (26, 8, 166, 120)  # the outline of the class file: left, top, right, bottom
BANDS = (40, 80)  # where its compartments meet
TABLE = "entity"
KEY_LINE = 58  # where the key column of the entity file ends
ROW = 20  # a column of a table

CARDINALITY = {
    "exactly one": "one",
    "zero or one": "zero-or-one",
    "one or many": "one-or-many",
    "zero or many": "zero-or-many",
}
SHORT = {"one": "exactly one", "many": "zero or many"}

# A class relation -> (the file of its line and the end at "to", the file of the end at "from").
RELATIONS = {
    "inherits": ("inheritance", None),
    "implements": ("realization", None),
    "owns": ("association", "composition"),
    "composition": ("association", "composition"),
    "has": ("association", "aggregation"),
    "aggregation": ("association", "aggregation"),
    "association": ("association", None),
    "uses": ("dependency", None),
    "dependency": ("dependency", None),
}


def files(spec, rel):
    """(the file of the line and its end at "to", the file of the end at "from")."""
    if spec["type"] == "er":
        start, end = (CARDINALITY[SHORT.get(e, e)] for e in rel["ends"])
        return end, start
    kind = rel.get("type", "association")
    end, start = RELATIONS[kind]
    if kind == "association" and rel.get("arrow"):
        end = "directed"
    return end, start


def end_words(spec, rel):
    """The words by each end of a class relation: the role, then the multiplicity."""
    if spec["type"] == "er":
        return "", ""
    ends = rel.get("ends") or ["", ""]
    roles = rel.get("roles") or ["", ""]
    return tuple(" ".join(p for p in (r, e) if p) for r, e in zip(roles, ends, strict=True))


# The boxes.


def boxes_of(spec):
    return spec["classes"] if spec["type"] == "class" else spec["tables"]


def eyebrow(b, names):
    kind = b.get("kind")
    return names.get(kind) or look.KIND_NAMES.get(kind, "")


def icon_of(b):
    return b.get("icon") or look.FOR_KIND.get(b.get("kind"))


def stereotype(b):
    return f"«{b['stereotype']}»" if b.get("stereotype") else ""


def keys(col):
    return " ".join(k.upper() for k in (col.get("key") or "").split())


def key_room(table):
    """The width of the key column: room for the longest key, such as PK FK."""
    return (
        max([text_width("PK", SUB)] + [text_width(keys(c), SUB) for c in table["columns"]]) + 2 * 8
    )


def head_size(b, names):
    """The width and height of the words in a box's head: the icon row, the stereotype, the name."""
    w, h = text_width(b["name"], TITLE), 18
    brow = eyebrow(b, names)
    if icon_of(b) or brow:
        w = max(w, ICON + (6 + text_width(brow, EYEBROW, 1.2) if brow else 0))
        h += ICON + 6
    if stereotype(b):
        w, h = max(w, text_width(stereotype(b), SUB)), h + PITCH
    return w, h


def band(lines):
    return 8 + PITCH * max(len(lines), 1) + 4


def compartments(b):
    return [b.get("fields", []), b.get("methods", [])]


def size(spec, b, names):
    w, h = head_size(b, names)
    if spec["type"] == "class":
        h += 2 * PAD_Y
        for lines in compartments(b):
            w = max([w] + [text_width(x, SUB) for x in lines])
            h += band(lines)
        return max(MIN_W, w + 2 * PAD_X), h
    cols = b["columns"]
    names_w = max(text_width(c["name"], SUB) for c in cols)
    types_w = max((text_width(c.get("type", ""), SUB) for c in cols), default=0)
    w = max(w + 2 * PAD_X, key_room(b) + PAD_X + names_w + (24 + types_w if types_w else 0) + PAD_X)
    return max(MIN_W, w), h + 2 * PAD_Y + 6 + ROW * len(cols) + 4


def rel_of(rel):
    """A relation as a state machine's transition, so its routes and lanes serve."""
    out = {k: rel[k] for k in ("from", "to", "loop", "route", "shift") if k in rel}
    if rel.get("label"):
        out["event"] = rel["label"]
    return out


def end_room(spec, rel, which):
    """How far an end reaches along its line: its head, and the words beside it."""
    words = end_words(spec, rel)[0 if which == "from" else 1]
    return max(24, END_GAP + text_width(words, LABEL) + 6 if words else 0)


def layout(spec, names):
    items = boxes_of(spec)
    sizes = {b["id"]: size(spec, b, names) for b in items}
    where = {b["id"]: (b["col"], b["row"]) for b in items}
    cols = sorted({c for c, _ in where.values()})
    rows = sorted({r for _, r in where.values()})
    colw = {c: max(sizes[b["id"]][0] for b in items if b["col"] == c) for c in cols}
    rowh = {r: max(sizes[b["id"]][1] for b in items if b["row"] == r) for r in rows}
    col_need, row_need = {}, {}

    def need(d, k, v):
        d[k] = max(d.get(k, 0), v)

    for rel in spec.get("relations", []):
        (c1, r1), (c2, r2) = where[rel["from"]], where[rel["to"]]
        label = rel.get("label", "")
        lw, lh = state.label_size(label) if label else (0, 0)
        if rel["from"] == rel["to"]:
            side = rel.get("loop", "above")
            if side in ("above", "below"):
                k = r1 if side == "below" else rows[max(rows.index(r1) - 1, 0)]
                need(row_need, k, SELF + lh + 24)
            else:
                k = c1 if side == "right" else cols[max(cols.index(c1) - 1, 0)]
                need(col_need, k, SELF + lw + 20)
            continue
        if rel.get("loop"):
            continue
        a, b = end_room(spec, rel, "from"), end_room(spec, rel, "to")
        if r1 == r2:
            need(col_need, min(c1, c2), a + b + (lw + 16 if lw else 0))
        else:
            # The words by the ends sit beside the line, above and below the label.
            need(row_need, min(r1, r2), 2 * 24 + (lh + 16 if lh else 8))
    xs, x = {}, 0
    for c in cols:
        xs[c] = x
        x += colw[c] + max(GAP_X, col_need.get(c, 0))
    ys, y = {}, 0
    for r in rows:
        ys[r] = y
        y += rowh[r] + max(GAP_Y, row_need.get(r, 0))
    out = {}
    for b in items:
        c, r = b["col"], b["row"]
        w, h = sizes[b["id"]]
        w = colw[c]  # the boxes of a column share its width
        out[b["id"]] = state.box(xs[c] + (colw[c] - w) / 2, ys[r] + (rowh[r] - h) / 2, w, h)
    return out


def route(rel, tr, boxes, lane):
    """The points of one line, and the center of its label. A relation from a box
    to itself is a loop wide enough for an end on each leg."""
    if rel["from"] != rel["to"]:
        return state.route(tr, boxes, lane)
    a = boxes[rel["from"]]
    side = rel.get("loop", "above")
    sf, _ = state.shifts(tr)
    d, x, y = SELF_HALF, a["x"] + sf, a["y"] + sf
    lw, lh = state.label_size(rel["label"]) if rel.get("label") else (0, 0)
    if side == "above":
        return (
            [(x - d, a["t"]), (x - d, a["t"] - SELF), (x + d, a["t"] - SELF), (x + d, a["t"])],
            (x, a["t"] - SELF - 4 - lh / 2),
        )
    if side == "below":
        return (
            [(x + d, a["b"]), (x + d, a["b"] + SELF), (x - d, a["b"] + SELF), (x - d, a["b"])],
            (x, a["b"] + SELF + 4 + lh / 2),
        )
    if side == "left":
        return (
            [(a["l"], y + d), (a["l"] - SELF, y + d), (a["l"] - SELF, y - d), (a["l"], y - d)],
            (a["l"] - SELF - 6 - lw / 2, y),
        )
    return (
        [(a["r"], y - d), (a["r"] + SELF, y - d), (a["r"] + SELF, y + d), (a["r"], y + d)],
        (a["r"] + SELF + 6 + lw / 2, y),
    )


# Drawing.


def draw_head(b, cx, y, t, names, color):
    """The icon row, the stereotype, and the name, centred on cx from the top at y."""
    out = []
    icon, brow = icon_of(b), eyebrow(b, names)
    if icon or brow:
        head = (ICON + 6 if icon else 0) + text_width(brow, EYEBROW, 1.2)
        hx = cx - head / 2
        if icon:
            out.append(
                look.glyph(icon, hx, y, ICON, color, b.get("animation", "default"))
            )
        if brow:
            out.append(
                f'<text x="{hx + (ICON + 6 if icon else 0):.1f}" y="{y + 14:.1f}" '
                f'font-size="{EYEBROW}" font-weight="700" letter-spacing="1.2" '
                f'fill="{t["sub"]}">{escape(brow)}</text>'
            )
        y += ICON + 6
    if stereotype(b):
        out.append(
            f'<text x="{cx:.1f}" y="{y + 12:.1f}" text-anchor="middle" font-size="{SUB}" '
            f'fill="{t["sub"]}">{escape(stereotype(b))}</text>'
        )
        y += PITCH
    italic = ' font-style="italic"' if b.get("abstract") else ""
    out.append(
        f'<text x="{cx:.1f}" y="{y + 14:.1f}" text-anchor="middle" font-size="{TITLE}" '
        f'font-weight="700"{italic} fill="{t["text"]}">{escape(b["name"])}</text>'
    )
    return out, y + 18


def draw_class(b, bx, t, names):
    color = look.accent(b)
    lft, top, r, bot = bx["l"], bx["t"], bx["r"], bx["b"]
    _, head = head_size(b, names)
    fields, methods = compartments(b)
    y1 = top + head + 2 * PAD_Y
    y2 = y1 + band(fields)
    left, upper, right, lower = RECT
    out = [
        assets.stretch(
            BOX,
            [(left, lft), (right, r)],
            [(upper, top), (BANDS[0], y1), (BANDS[1], y2), (lower, bot)],
            color,
            b.get("animation", "default"),
        )
    ]
    words, _ = draw_head(b, (lft + r) / 2, top + PAD_Y, t, names, color)
    out += words
    for y, lines in ((y1, fields), (y2, methods)):
        for j, line in enumerate(lines):
            out.append(
                f'<text x="{lft + PAD_X:.1f}" y="{y + 8 + 11 + PITCH * j:.1f}" '
                f'font-size="{SUB}" fill="{t["text"]}">{escape(line)}</text>'
            )
    return out


def draw_table(b, bx, t, names):
    color = look.accent(b)
    lft, top, r, bot = bx["l"], bx["t"], bx["r"], bx["b"]
    _, head = head_size(b, names)
    y1 = top + head + 2 * PAD_Y
    key = lft + key_room(b)
    left, upper, right, lower = RECT
    out = [
        assets.stretch(
            TABLE,
            [(left, lft), (KEY_LINE, key), (right, r)],
            [(upper, top), (BANDS[0], y1), (lower, bot)],
            color,
            b.get("animation", "default"),
        )
    ]
    words, _ = draw_head(b, (lft + r) / 2, top + PAD_Y, t, names, color)
    out += words
    for j, col in enumerate(b["columns"]):
        cy = y1 + 6 + 14 + ROW * j
        if keys(col):
            out.append(
                f'<text x="{(lft + key) / 2:.1f}" y="{cy:.1f}" text-anchor="middle" '
                f'font-size="{SUB}" font-weight="700" fill="{t["sub"]}">{keys(col)}</text>'
            )
        out.append(
            f'<text x="{key + PAD_X:.1f}" y="{cy:.1f}" font-size="{SUB}" '
            f'fill="{t["text"]}">{escape(col["name"])}</text>'
        )
        if col.get("type"):
            out.append(
                f'<text x="{r - PAD_X:.1f}" y="{cy:.1f}" text-anchor="end" font-size="{SUB}" '
                f'fill="{t["sub"]}">{escape(col["type"])}</text>'
            )
    return out


def end_place(pts, which, words):
    """Where the words by one end go: beside the line, close to the box. Returns
    (x, y) of the words' start and baseline."""
    (px, py), (qx, qy) = (pts[0], pts[1]) if which == "from" else (pts[-1], pts[-2])
    w = text_width(words, LABEL)
    if py == qy:  # a level end: the words above the line
        x = px - END_GAP - w if qx < px else px + END_GAP
        return x, py - 11
    x = px + 11  # an upright end: the words to the right of the line
    return x, (py + 15 if qy > py else py - 7)


# Checks.


def whole(v):
    return isinstance(v, int) and not isinstance(v, bool)


def is_text_list(v):
    return isinstance(v, list) and all(isinstance(x, str) for x in v)


def check_types(spec):
    """Every part of the spec has the type the drawing needs, or a plain message
    says which one does not. The error is a ValueError, as for any other bad spec."""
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
    what = "classes" if spec["type"] == "class" else "tables"
    items = spec.get(what, [])
    if not isinstance(items, list) or not all(isinstance(x, dict) for x in items):
        raise ValueError(f"'{what}' must be a list of objects")
    for b in items:
        bid = b.get("id")
        if not isinstance(bid, str):
            raise ValueError(f"every box in '{what}' needs an 'id' that is text")  # noqa: TRY004
        if not whole(b.get("col")) or not whole(b.get("row")):
            raise ValueError(f"'{bid}' needs a whole number for 'col' and 'row'")
        for key in ("name", "kind", "icon", "color", "stereotype", "animation"):
            if key in b and not isinstance(b[key], str):
                raise ValueError(f"'{bid}': '{key}' must be text")
        if "abstract" in b and not isinstance(b["abstract"], bool):
            raise ValueError(f"'{bid}': 'abstract' must be true or false")
        for key in ("fields", "methods"):
            if key in b and not is_text_list(b[key]):
                raise ValueError(f"'{bid}': '{key}' must be a list of text, one line each")
        if spec["type"] == "er":
            cols = b.get("columns", [])
            if not isinstance(cols, list) or not all(isinstance(c, dict) for c in cols):
                raise ValueError(f"table '{bid}': 'columns' must be a list of objects")
            for c in cols:
                for key in ("name", "type", "key"):
                    if key in c and not isinstance(c[key], str):
                        raise ValueError(f"table '{bid}': a column's '{key}' must be text")
    rels = spec.get("relations", [])
    if not isinstance(rels, list) or not all(isinstance(x, dict) for x in rels):
        raise ValueError("'relations' must be a list of objects")
    for rel in rels:
        for key in ("from", "to", "type", "label", "loop", "route"):
            if key in rel and not isinstance(rel[key], str):
                raise ValueError(f"a relation's '{key}' must be text")
        for key in ("ends", "roles"):
            if key in rel and not (is_text_list(rel[key]) and len(rel[key]) == 2):
                raise ValueError(f"a relation's '{key}' must be a pair of text: [from, to]")
        if "arrow" in rel and not isinstance(rel["arrow"], bool):
            raise ValueError("a relation's 'arrow' must be true or false")
        shift = rel.get("shift", 0)
        if not (
            state.number(shift)
            or (isinstance(shift, list) and len(shift) == 2 and all(state.number(v) for v in shift))
        ):
            raise ValueError("a relation's shift is a number, or a pair [from, to]")


def check(spec):
    """Stop with a plain message when a spec cannot be drawn."""
    check_types(spec)
    for key in ("title", "desc"):
        if not spec.get(key):
            raise ValueError(f"the diagram needs a '{key}'")
    noun = "class" if spec["type"] == "class" else "table"
    what = "classes" if noun == "class" else "tables"
    items = spec.get(what)
    if not items:
        raise ValueError(f"the diagram has no {what}")
    seen, cells = set(), {}
    kinds = set(look.KINDS)
    for b in items:
        bid = b["id"]
        if not bid:
            raise ValueError(f"every {noun} needs an 'id'")
        if bid in seen:
            raise ValueError(f"two {what} share the id '{bid}'")
        seen.add(bid)
        if not b.get("name"):
            raise ValueError(f"{noun} '{bid}' needs a 'name'")
        if b.get("kind", "neutral") not in kinds:
            raise ValueError(f"{noun} '{bid}': kind must be one of {', '.join(sorted(kinds))}")
        if b.get("icon"):
            assets.size(b["icon"])
        if b.get("color"):
            assets.color_of(b["color"])
        where = (b["col"], b["row"])
        if where in cells:
            raise ValueError(f"'{cells[where]}' and '{bid}' share col {b['col']}, row {b['row']}")
        cells[where] = bid
        if noun == "table":
            if not b.get("columns"):
                raise ValueError(f"table '{bid}' needs 'columns'")
            for c in b["columns"]:
                if not c.get("name"):
                    raise ValueError(f"table '{bid}': every column needs a 'name'")
                if c.get("key") not in (None, "", "pk", "fk", "pk fk"):
                    raise ValueError(
                        f"table '{bid}', column '{c['name']}': key must be 'pk', 'fk', or 'pk fk'"
                    )
    for rel in spec.get("relations", []):
        for end in ("from", "to"):
            if rel.get(end) not in seen:
                raise ValueError(f"a relation {end} '{rel.get(end)}', which is not a {noun}")
        if rel.get("loop") not in (None, *state.SIDES):
            raise ValueError(f"a relation's loop must be one of {', '.join(state.SIDES)}")
        if rel.get("route") not in (None, *state.ROUTES):
            raise ValueError(f"a relation's route must be one of {', '.join(state.ROUTES)}")
        if noun == "class":
            if rel.get("type", "association") not in RELATIONS:
                raise ValueError(f"no relation '{rel['type']}'; use one of {', '.join(RELATIONS)}")
            if rel.get("type") in PARENTS and rel["from"] == rel["to"]:
                raise ValueError(f"class '{rel['from']}' {rel['type']} itself")
        else:
            ends = rel.get("ends")
            known = (*CARDINALITY, *SHORT)
            if not ends or any(e not in known for e in ends):
                raise ValueError(
                    f"an ER relation {rel['from']} -> {rel['to']} needs 'ends', a "
                    f"pair of: {', '.join(known)}"
                )
    if noun == "class":
        check_parents(spec.get("relations", []))


PARENTS = ("inherits", "implements")


def check_parents(rels):
    """No class is its own parent, through any chain of inherits and implements."""
    up = {}
    for rel in rels:
        if rel.get("type") in PARENTS:
            up.setdefault(rel["from"], []).append(rel["to"])
    done = set()
    for start in up:
        path, stack = [], [(start, iter(up.get(start, [])))]
        path.append(start)
        while stack:
            node, kids = stack[-1]
            kid = next(kids, None)
            if kid is None:
                done.add(node)
                stack.pop()
                path.pop()
            elif kid in path:
                ring = [*path[path.index(kid) :], kid]
                raise ValueError("inherits and implements go in a circle: " + " -> ".join(ring))
            elif kid not in done:
                path.append(kid)
                stack.append((kid, iter(up.get(kid, []))))


def draw(spec, theme):
    if isinstance(spec, dict) and spec.get("type") not in ("class", "er"):
        raise ValueError("diagram.model draws a 'class' or an 'er' diagram")
    check(spec)
    t = THEMES[theme]
    names = {k: v.upper() for k, v in (spec.get("names") or {}).items()}
    boxes = layout(spec, names)
    by_id = {b["id"]: b for b in boxes_of(spec)}
    rels = spec.get("relations", [])
    fake = {"states": [{"id": k} for k in boxes], "transitions": [rel_of(r) for r in rels]}
    lanes = state.loop_lanes(fake, boxes, range(len(rels)))
    seen = []
    for bx in boxes.values():
        seen += [(bx["l"], bx["t"]), (bx["r"], bx["b"])]

    lines, words = [], []
    for i, rel in enumerate(rels):
        pts, mid = route(rel, fake["transitions"][i], boxes, lanes.get(i))
        seen += pts
        end, start = files(spec, rel)
        lines.append(assets.connector(pts, look.accent(by_id[rel["from"]]), end, start, ARROW))
        for which, text in zip(("from", "to"), end_words(spec, rel), strict=True):
            if not text:
                continue
            x, y = end_place(pts, which, text)
            seen += [(x, y - LABEL * 0.8), (x + text_width(text, LABEL), y + LABEL * 0.25)]
            words.append(
                f'<text class="end" x="{x:.1f}" y="{y:.1f}" font-size="{LABEL}" '
                f'fill="{t["sub"]}">{escape(text)}</text>'
            )
        if rel.get("label"):
            out, (w, h) = look.label(rel["label"], *mid, t)
            seen += [(mid[0] - w / 2, mid[1] - h / 2), (mid[0] + w / 2, mid[1] + h / 2)]
            words += out
    one = draw_class if spec["type"] == "class" else draw_table
    body = [part for b in boxes_of(spec) for part in one(b, boxes[b["id"]], t, names)]
    x0 = min(p[0] for p in seen) - MARGIN
    y0 = min(p[1] for p in seen) - MARGIN
    x1 = max(p[0] for p in seen) + MARGIN
    y1 = max(p[1] for p in seen) + MARGIN
    return look.page(spec, theme, x0, y0, x1 - x0, y1 - y0, lines + body + words)
