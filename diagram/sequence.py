"""Draw a UML sequence diagram as SVG, in a light and a dark theme.

    from diagram import draw
    svg = draw(spec, "light")   # or "dark"

A spec is a dict, often read from JSON:

    {"type": "sequence",
     "title": "Short name of the diagram",
     "desc": "What it shows, in one or two sentences, for a screen reader.",
     "names": {"server": "Your machine"},
     "participants": [{"id": "driver", "text": "The driver\\nOne line under it",
                       "kind": "you" | "ai" | "server" | "check" | "advisor",
                       "color": "blue", "icon": "deploy", "tag": "OWN LABEL",
                       "animation": "default"}],
     "messages": [{"from": "driver", "to": "gate", "text": "judge the try",
                   "reply": true, "tone": "pass" | "fail", "note": "a small line"}],
     "activations": [{"on": "gate", "from": 2, "to": 5}],
     "frames": [{"kind": "alt" | "loop" | "opt", "from": 3, "to": 6,
                 "label": "until a try passes",
                 "guards": [{"at": 3, "text": "tests pass"}, {"at": 5, "text": "else"}]}]}

The design:
- Participants stand in a row across the top, in the order given, each the
  "lifeline" file: a head with its icon, the small label of its kind, and its
  title, over a dashed line that runs down the page in the file's dashes.
  "kind", "color", "icon", "tag", "animation", and "names" work as in a flow.
- Messages run down the page in time order, one row each. "text" sits above
  the line. A call is the "message" connector. "reply": true makes a reply:
  the "reply" connector, a dashed line with an open head, as in UML. A message
  whose "from" and "to" are the same participant is a self-message: a short
  loop out to the right and back to the same lifeline, with its label beside
  the loop. "tone" gives a message that passes the cyan accent, one that fails
  the pink. "note" adds one small line under the arrow.
- "activations" draw the "activation" file, a narrow bar, on the lifeline of
  "on", in that participant's accent, from the row of message "from" to the
  row of message "to". Messages count from 0. A bar inside another bar on the
  same lifeline sits a little to the right.
- "frames" draw the frame "frame-tab-wide" around the rows of messages "from"
  to "to", with a tag in its tab
  in its top left corner: "loop" (the messages repeat), "alt" (one of two or
  more ways happens), or "opt" (the messages happen only when the guard
  holds). "label" goes beside the tag. A guard is a condition in brackets; the
  brackets are added when the text has none. A guard "at" the frame's first
  message goes beside the tag. In an alt, each later guard starts a new part
  of the frame, under the "association" connector. Frames may nest, but may
  not cross.
- The gap between two neighboring lifelines is wide enough for the widest
  label that sits in it. A message's label sits in the first gap it crosses.
- The messages run their dash all the time. The lifelines and the bars run
  their file's dash one after another. With "reduce motion" set, nothing moves.

The output is plain SVG: real text, a viewBox, role="img" with a title and a
description named by aria-labelledby, no scripts, and no external files.
"""

from xml.sax.saxutils import escape

from diagram import assets, look
from diagram.look import LABEL, THEMES, text_width

FRAME_KINDS = ("alt", "loop", "opt")
NOTE = 10.5
BAR, NEST = 12, 5  # an activation bar's width; how far a bar inside another moves right
ACTIVATION = "activation"
# The bar of the activation file, and its round corners: stops of (file, page offset).
BAR_X = ((22, -BAR / 2), (26, -BAR / 2 + 4), (38, BAR / 2 - 4), (42, BAR / 2))
BAR_Y = ((8, 0), (12, 4))  # from the top; the bottom mirrors it
LOOP, SELF_H = 30, 26  # how far a self-message goes out, and how far down it comes back
MIN_W, GAP, MARGIN = 150, 28, 24
LABEL_H, TAG_H = 20, 38  # a label; the tab of frame-tab-wide, from its top
# The lifeline file: its head runs from x=37 to x=155 and from y=8 to y=43, and its line
# from there down, in dashes of 10 with gaps of 8, at x=96.
HEAD, DASH = (37, 8, 155, 43), (10, 8)
TAB = "frame-tab-wide"
ARROW = 0.5
ROW_GAP, FRAME_STEP = 12, 12


def label_w(s):
    return text_width(s, LABEL) + 14


def bracket(s):
    s = s.strip()
    return s if s.startswith("[") else f"[{s}]"


def _is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


# The type of each field: (fields that must be there, fields that may be there).
FIELDS = {
    "participant": (
        {"id": str, "text": str},
        {"kind": str, "icon": str, "tag": str, "color": str, "animation": str},
    ),
    "message": ({"from": str, "to": str, "text": str}, {"reply": bool, "tone": str, "note": str}),
    "activation": ({"on": str, "from": _is_int, "to": _is_int}, {}),
    "frame": ({"kind": str, "from": _is_int, "to": _is_int}, {"label": str, "guards": list}),
    "guard": ({"at": _is_int, "text": str}, {}),
}
TYPE_WORDS = {str: "words", bool: "true or false", list: "a list", _is_int: "a whole number"}


def _fits(value, want):
    return want(value) if want is _is_int else isinstance(value, want)


def check_types(spec):
    """Stop with a plain message when a part of the spec has the wrong type.

    It raises ValueError, not TypeError: the build and the driver catch
    ValueError as a spec that cannot be drawn."""
    if not isinstance(spec, dict):
        raise ValueError("the spec must be an object")  # noqa: TRY004
    for key in ("title", "desc"):
        if key in spec and not isinstance(spec[key], str):
            raise ValueError(f"'{key}' must be words")
    names = spec.get("names")
    if names is not None and not (
        isinstance(names, dict)
        and all(isinstance(k, str) and isinstance(v, str) for k, v in names.items())
    ):
        raise ValueError(
            '\'names\' must be an object of kind to label, such as {"server": "Your machine"}'
        )

    def items(key, what, inside):
        found = inside.get(key)
        if found is None:
            return []
        if not isinstance(found, list):
            raise ValueError(f"'{key}' must be a list")  # noqa: TRY004
        for i, item in enumerate(found):
            if not isinstance(item, dict):
                raise ValueError(f"{what} {i} must be an object")  # noqa: TRY004
            need, may = FIELDS[what]
            for field in need:
                if field not in item:
                    raise ValueError(f"{what} {i} needs '{field}'")
            for field, want in {**need, **may}.items():
                if field in item and not _fits(item[field], want):
                    raise ValueError(f"{what} {i}: '{field}' must be {TYPE_WORDS[want]}")
        return found

    items("participants", "participant", spec)
    items("messages", "message", spec)
    items("activations", "activation", spec)
    for f in items("frames", "frame", spec):
        items("guards", "guard", f)


def check(spec):
    """Stop with a plain message when a spec cannot be drawn."""
    check_types(spec)
    for key in ("title", "desc"):
        if not spec.get(key):
            raise ValueError(f"the diagram needs a '{key}'")
    people = spec.get("participants")
    if not people:
        raise ValueError("the sequence diagram has no participants")
    kinds = set(look.KINDS)
    ids = []
    for p in people:
        if not p["id"] or not p["text"]:
            raise ValueError("each participant needs an 'id' and a 'text'")
        if p.get("kind", "neutral") not in kinds:
            raise ValueError(
                f"participant '{p['id']}': kind must be one of {', '.join(sorted(kinds))}"
            )
        if p.get("icon"):
            assets.size(p["icon"])
        if p.get("color"):
            assets.color_of(p["color"])
        ids.append(p["id"])
    if len(ids) != len(set(ids)):
        raise ValueError("two participants share an id")
    for k in spec.get("names") or {}:
        if k not in kinds:
            raise ValueError(f"'names' renames '{k}', which is not a kind")
    messages = spec.get("messages") or []
    for i, m in enumerate(messages):
        for end in ("from", "to"):
            if m.get(end) not in ids:
                raise ValueError(
                    f"message {i} goes {end} '{m.get(end)}', which is not a participant"
                )
        if not m.get("text"):
            raise ValueError(f"message {i} has no text")
        if m.get("tone") not in (None, *look.TONES):
            raise ValueError(f"message {i}: tone must be one of {', '.join(look.TONES)}")
    count = len(messages)

    def rows(what, a, b):
        if not (isinstance(a, int) and isinstance(b, int)) or not 0 <= a <= b < count:
            raise ValueError(
                f"{what} runs from message {a} to message {b}, but the messages "
                f"are numbered 0 to {count - 1}"
            )

    for a in spec.get("activations") or []:
        if a.get("on") not in ids:
            raise ValueError(f"an activation is on '{a.get('on')}', which is not a participant")
        rows(f"the activation on '{a['on']}'", a.get("from"), a.get("to"))
    frames = spec.get("frames") or []
    for i, f in enumerate(frames):
        if f.get("kind") not in FRAME_KINDS:
            raise ValueError(f"frame {i}: kind must be one of {', '.join(FRAME_KINDS)}")
        rows(f"frame {i}", f.get("from"), f.get("to"))
        ats = [g.get("at") for g in f.get("guards") or []]
        for at in ats:
            if not isinstance(at, int) or not f["from"] <= at <= f["to"]:
                raise ValueError(f"frame {i} has a guard at message {at}, outside the frame")
        if len(ats) != len(set(ats)):
            raise ValueError(f"frame {i} has two guards at one message")
        if f["kind"] != "alt" and any(at != f["from"] for at in ats):
            raise ValueError(
                f"frame {i}: only an alt has more than one part; a {f['kind']} "
                "has one guard, at its first message"
            )
    for i, f in enumerate(frames):
        for j, g in enumerate(frames[i + 1 :], i + 1):
            apart = f["to"] < g["from"] or g["to"] < f["from"]
            inside = (f["from"] <= g["from"] and g["to"] <= f["to"]) or (
                g["from"] <= f["from"] and f["to"] <= g["to"]
            )
            if not (apart or inside):
                raise ValueError(f"frames {i} and {j} cross; a frame must hold another whole")


def inner_first(frames):
    """Frame indexes, each after every frame it holds."""
    return sorted(range(len(frames)), key=lambda k: (frames[k]["to"] - frames[k]["from"], -k))


def holds(f, g):
    return f is not g and f["from"] <= g["from"] and g["to"] <= f["to"]


def tag_w(f):
    return text_width(f["kind"], LABEL) + 16


def head_text(f):
    """The words beside a frame's tag: its label, then the guard at its first row."""
    parts = [f.get("label", "")]
    parts += [bracket(g["text"]) for g in f.get("guards") or [] if g["at"] == f["from"]]
    return " ".join(p for p in parts if p)


def later_guards(f):
    return sorted((g for g in f.get("guards") or [] if g["at"] != f["from"]), key=lambda g: g["at"])


def layout(spec):
    """Where everything goes: lifeline x, rows, bars, and frames."""
    people = spec["participants"]
    messages = spec.get("messages") or []
    frames = spec.get("frames") or []
    col = {p["id"]: i for i, p in enumerate(people)}
    n = len(people)
    scale = head_scale(people)
    box_w = (HEAD[2] - HEAD[0]) * scale
    box_h = (HEAD[3] - HEAD[1]) * scale
    need = [box_w + GAP] * max(n - 1, 0)
    right_room = BAR / 2 + NEST + 12  # room right of the last lifeline
    side = BAR + 2 * NEST + 28  # a label's room from the two lifelines beside it

    def room(c, width):
        nonlocal right_room
        if c < n - 1:
            need[c] = max(need[c], width)
        else:
            right_room = max(right_room, width)

    for m in messages:
        a, b = col[m["from"]], col[m["to"]]
        w = max(label_w(m["text"]), text_width(m.get("note", ""), NOTE))
        if a == b:
            room(a, BAR / 2 + NEST + LOOP + 10 + w + 14 + BAR / 2)
        else:
            need[min(a, b) if a < b else a - 1] = max(need[min(a, b) if a < b else a - 1], w + side)

    # Frames: the lifelines each one spans, and its room left and right of them.
    spans, pad_l, pad_r = {}, {}, {}
    for k in inner_first(frames):
        f = frames[k]
        used = {col[m[e]] for m in messages[f["from"] : f["to"] + 1] for e in ("from", "to")}
        inner = [j for j in range(len(frames)) if holds(f, frames[j]) and j != k]
        for j in inner:
            used |= set(range(spans[j][0], spans[j][1] + 1))
        lo, hi = min(used), max(used)
        spans[k] = (lo, hi)
        pad_l[k] = max(
            [tag_w(f) + 8 + BAR / 2 + NEST]
            + [pad_l[j] + FRAME_STEP for j in inner if spans[j][0] == lo]
        )
        texts = [head_text(f)] + [bracket(g["text"]) for g in later_guards(f)]
        words = BAR / 2 + NEST + 10 + max(text_width(s, LABEL) for s in texts) + 12
        right = [BAR / 2 + NEST + 12] + [pad_r[j] + FRAME_STEP for j in inner if spans[j][1] == hi]
        for m in messages[f["from"] : f["to"] + 1]:
            if m["from"] == m["to"] and col[m["from"]] == hi:
                w = max(label_w(m["text"]), text_width(m.get("note", ""), NOTE))
                right.append(BAR / 2 + NEST + LOOP + 10 + w + 12)
        if lo == hi:
            right.append(words)
        elif lo < n - 1:
            need[lo] = max(need[lo], words + BAR / 2 + NEST)
        pad_r[k] = max(right)
        if lo > 0:
            need[lo - 1] = max(need[lo - 1], pad_l[k] + BAR / 2 + NEST + 12)
        room(hi, pad_r[k] + (BAR / 2 + NEST + 12 if hi < n - 1 else 0))

    xs = [0.0]
    for d in need:
        xs.append(xs[-1] + d)

    # Rows, top to bottom.
    rows = []
    y = box_h + 24
    frame_top, frame_bottom, dividers = {}, {}, []
    for i, m in enumerate(messages):
        starting = sorted(
            (k for k, f in enumerate(frames) if f["from"] == i),
            key=lambda k: (frames[k]["from"] - frames[k]["to"], k),
        )
        for k in starting:
            frame_top[k] = y
            y += TAG_H + 8
        for k, f in enumerate(frames):
            for g in later_guards(f):
                if g["at"] == i:
                    y += 4
                    dividers.append((k, y, bracket(g["text"])))
                    y += 24
        if m["from"] == m["to"]:
            top = y
            line = top + 6
            back = line + SELF_H
            bottom = back + 8 + (14 if m.get("note") else 0)
        else:
            top = y
            line = top + LABEL_H + 7
            back = line
            bottom = line + (20 if m.get("note") else 8)
        rows.append({"top": top, "y": line, "y2": back, "bottom": bottom})
        y = bottom
        ending = sorted(
            (k for k, f in enumerate(frames) if f["to"] == i),
            key=lambda k: (frames[k]["to"] - frames[k]["from"], -k),
        )
        for k in ending:
            y += 8
            frame_bottom[k] = y
        y += ROW_GAP

    # Activation bars, each a little right of any bar it sits in.
    bars = []
    for a in spec.get("activations") or []:
        depth = sum(
            1 for b in bars if b["on"] == a["on"] and b["from"] <= a["from"] and a["to"] <= b["to"]
        )
        bars.append(
            {
                "on": a["on"],
                "from": a["from"],
                "to": a["to"],
                "x": xs[col[a["on"]]] + depth * NEST,
                "top": rows[a["from"]]["y"] - 6,
                "bottom": rows[a["to"]]["y2"] + 6,
            }
        )

    boxes = []
    for i in range(n):
        left = xs[i] - box_w / 2
        boxes.append(
            {"l": left, "r": left + box_w, "t": 0.0, "b": box_h, "x": xs[i], "y": box_h / 2}
        )
    out_frames = []
    for k, f in enumerate(frames):
        lo, hi = spans[k]
        out_frames.append(
            {
                "l": xs[lo] - pad_l[k],
                "r": xs[hi] + pad_r[k],
                "lo": lo,
                "t": frame_top[k],
                "b": frame_bottom[k],
            }
        )
    return {
        "xs": xs,
        "col": col,
        "rows": rows,
        "bars": bars,
        "boxes": boxes,
        "frames": out_frames,
        "dividers": dividers,
        "end": y + 8,
        "scale": scale,
        "right_room": right_room,
    }


def edge(lay, who, i, y, toward):
    """Where a message at row i meets the lifeline of `who`: the side of its bar
    that faces `toward` (+1 right, -1 left), or the lifeline itself."""
    x = lay["xs"][lay["col"][who]]
    on = [b for b in lay["bars"] if b["on"] == who and b["top"] <= y <= b["bottom"]]
    if not on:
        return x
    if toward > 0:
        return max(b["x"] for b in on) + BAR / 2
    return min(b["x"] for b in on) - BAR / 2


def points(lay, m, i):
    """The points of message i's line."""
    r = lay["rows"][i]
    col = lay["col"]
    if m["from"] == m["to"]:
        sx = edge(lay, m["from"], i, r["y"], 1)
        ex = edge(lay, m["from"], i, r["y2"], 1)
        out = max(sx, ex) + LOOP
        return [(sx, r["y"]), (out, r["y"]), (out, r["y2"]), (ex, r["y2"])]
    way = 1 if col[m["to"]] > col[m["from"]] else -1
    return [
        (edge(lay, m["from"], i, r["y"], way), r["y"]),
        (edge(lay, m["to"], i, r["y"], -way), r["y"]),
    ]


def head_scale(people):
    """The one scale of the lifeline file at which every head holds its words: the icon,
    the small label, and the title on one row each, and the lines under them."""
    scale = 1.0
    for p in people:
        w, h = look.words_size(p)
        scale = max(scale, (w + 16) / (HEAD[2] - HEAD[0]), (h + 10) / (HEAD[3] - HEAD[1]))
    return scale


def lifeline(p, x, top, end, scale, t):
    """A participant: the lifeline file, with its words in its head, and its line of dashes
    drawn on down to the end of the diagram, at the file's own dash and gap."""
    color = look.accent(p)
    w = assets.size("lifeline")[0] * scale
    left = x - w / 2
    out = [
        assets.place(
            "lifeline", left, top - HEAD[1] * scale, w, color, p.get("animation", "default")
        )
    ]
    _, h = look.words_size(p)
    icon = p.get("icon") or look.FOR_KIND.get(p.get("kind"))
    out += look.words(
        p, x, top + (HEAD[3] - HEAD[1]) * scale / 2 - h / 2, t, icon=icon, color=color
    )
    # The file's dashes reach y=123; the line goes on below them with the same rhythm.
    y, d = top + (123 - HEAD[1]) * scale + DASH[1] * scale, []
    while y < end:
        d.append(f"M{x:.1f} {y:.1f}V{min(y + DASH[0] * scale, end):.1f}")
        y += sum(DASH) * scale
    if d:
        out.append(
            f'<g data-asset="lifeline" fill="none" stroke="{color}" stroke-width="3" '
            f'stroke-linecap="round"><path d="{"".join(d)}" stroke-opacity=".65"/></g>'
        )
    return out


def draw(spec, theme):
    check(spec)
    t = THEMES[theme]
    names = {k: v.upper() for k, v in (spec.get("names") or {}).items()}
    people = [
        dict(p, kind_name=names[p["kind"]]) if p.get("kind") in names else p
        for p in spec["participants"]
    ]
    by_id = {p["id"]: p for p in people}
    messages = spec.get("messages") or []
    lay = layout(spec)
    xs, rows = lay["xs"], lay["rows"]
    seen = [(b["l"], b["t"] - HEAD[1] * lay["scale"]) for b in lay["boxes"]] + [
        (b["r"], b["b"]) for b in lay["boxes"]
    ]
    seen += [(xs[-1] + lay["right_room"], lay["end"])]

    frames, frame_words = [], []
    for f, box in zip(spec.get("frames") or [], lay["frames"], strict=True):
        lft, r, top, b = box["l"], box["r"], box["t"], box["b"]
        seen += [(lft, top), (r, b)]
        # The frame file draws its line 10 units in from its edge.
        frames.append(
            assets.frame(
                TAB, lft - 10, top - 10, r - lft + 20, b - top + 20, look.accent({}), line=0.4
            )
        )
        frame_words.append(
            f'<text x="{lft + 12:.1f}" y="{top + 24:.1f}" font-size="{LABEL}" '
            f'font-weight="700" fill="{t["text"]}">{escape(f["kind"])}</text>'
        )
        words = head_text(f)
        x = lft + 180  # past the tab of the frame file, which ends 180 units from its edge
        if words:
            frame_words.append(
                f'<text x="{x:.1f}" y="{top + 24:.1f}" font-size="{LABEL}" '
                f'fill="{t["sub"]}">{escape(words)}</text>'
            )
    for k, y, text in lay["dividers"]:
        box = lay["frames"][k]
        frames.append(
            assets.connector(
                [(box["l"], y), (box["r"], y)], look.accent({}), "association", None, 0.5
            )
        )
        frame_words.append(
            f'<text x="{max(xs[box["lo"]] + NEST + 10, box["l"] + 12):.1f}" y="{y + 16:.1f}" '
            f'font-size="{LABEL}" fill="{t["sub"]}">{escape(text)}</text>'
        )

    arrows, labels = [], []
    for i, m in enumerate(messages):
        pts = points(lay, m, i)
        r = rows[i]
        if m.get("tone"):
            color = assets.color_of(look.TONES[m["tone"]])
        else:
            color = look.accent(by_id[m["from"]])
        arrows.append(
            assets.connector(pts, color, "reply" if m.get("reply") else "message", None, ARROW)
        )
        seen += pts
        if m["from"] == m["to"]:
            lx = pts[1][0] + 10
            ly = (r["y"] + r["y2"]) / 2
            out, (w, h) = look.label(m["text"], lx + label_w(m["text"]) / 2, ly, t)
            note_x, note_y, anchor = lx, r["y2"] + 18, "start"
            area = (lx, ly - h / 2, lx + w, ly + h / 2)
        else:
            a, b = lay["col"][m["from"]], lay["col"][m["to"]]
            g = a if b > a else a - 1
            cx = (xs[g] + xs[g + 1]) / 2
            out, (w, h) = look.label(m["text"], cx, r["y"] - 7 - LABEL_H / 2, t)
            note_x, note_y, anchor = cx, r["y"] + 15, "middle"
            area = (cx - w / 2, r["y"] - 7 - LABEL_H, cx + w / 2, r["y"] - 7)
        labels += out
        seen += [area[:2], area[2:]]
        if m.get("note"):
            labels.append(
                f'<text x="{note_x:.1f}" y="{note_y:.1f}" text-anchor="{anchor}" '
                f'font-size="{NOTE}" fill="{t["sub"]}">{escape(m["note"])}</text>'
            )
            nw = text_width(m["note"], NOTE)
            left = note_x - nw / 2 if anchor == "middle" else note_x
            seen += [(left, note_y - 10), (left + nw, note_y + 3)]

    body = []
    for p, bx in zip(people, lay["boxes"], strict=True):
        body += lifeline(p, bx["x"], bx["t"], lay["end"], lay["scale"], t)
    by_id = {p["id"]: p for p in people}
    for b in lay["bars"]:
        top, bottom = b["top"], b["bottom"]
        ys = [(f, top + d) for f, d in BAR_Y] + [(128 - f, bottom - d) for f, d in reversed(BAR_Y)]
        body.append(
            assets.stretch(
                ACTIVATION,
                [(f, b["x"] + d) for f, d in BAR_X],
                ys,
                look.accent(by_id[b["on"]]),
                by_id[b["on"]].get("animation", "default"),
                line=0.6,
            )
        )

    x0 = min(p[0] for p in seen) - MARGIN
    y0 = min(p[1] for p in seen) - MARGIN
    x1 = max(p[0] for p in seen) + MARGIN
    y1 = max(p[1] for p in seen) + MARGIN
    return look.page(
        spec, theme, x0, y0, x1 - x0, y1 - y0, frames + body + arrows + frame_words + labels
    )
