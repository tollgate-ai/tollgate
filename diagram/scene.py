"""Draw a scene as SVG, in a light and a dark theme: assets on an isometric floor.

    from diagram import draw
    svg = draw(spec, "light")   # or "dark"

A scene is the big picture: the places and the people, and who talks to whom.
Objects stand on the floor. Steps run between them, numbered in order. The words of each
step sit in a legend under the picture, so no label crosses a lane.

    {"type": "scene",
     "title": "Short name of the diagram",
     "desc": "What it shows, in one or two sentences, for a screen reader.",
     "caption": ["Big title", "one line under it"],
     "zones": [{"at": [x0, y0, x1, y1], "kind": "server", "color": "cyan",
                "frame": "frame-rounded-wide", "label": "Okta"}],
     "objects": [{"id": "sam", "asset": "person", "at": [0, 0], "head": "Sam",
                  "sub": "signs in once", "size": 1, "color": "blue",
                  "animation": "default" | "none" | "blink" | "lift" | "spin"}],
     "steps": [{"from": "sam", "to": "app", "text": "Sam signs in",
                "kind": "you" | "ai" | "server" | "check" | "advisor",
                "tone": "pass" | "fail", "end": "straight-pulse", "route": "xy" | "yx",
                "at": 0.5}]}

The design:
- Ground units: x runs down-right on the page, y runs down-left. Put what happens first
  on the left or at the top. Keep objects 300 units or more apart.
- An object is an asset (diagram/assets.py) on the point "at". A design with an isometric
  file stands there as that file; a flat design lies on the floor with its relief. It keeps
  the colours of its file, or takes "color". "head" is its name, "sub" one short line.
- A step is a connector asset from one object to another, numbered in the order listed.
  It runs along x first and then along y; "route": "yx" runs along y first, to go round
  an object. A reply is a step the other way: it runs beside the request. "at" is where
  the number sits on the lane. Its circle and legend key share the lane colour.
  A tone overrides a custom colour, which overrides the role. "end" names the arrow's file, as in a flow.
- The objects run their own motion one after the other; the lanes run their dash all the
  time. Both stop for a reader who asks for less motion.
- A zone is a frame asset laid on the floor under the objects that belong together, with
  its label over its top corner. A long caption breaks into lines of about 130 pixels.
- A C4 spec with "style": "isometric" is drawn as a scene too: see from_c4().
"""

import itertools
import math
from xml.sax.saxutils import escape, quoteattr

from diagram import assets, look
from diagram.look import THEMES, text_width

SCALE = 0.8  # ground units to pixels
OBJECT = 160  # an object's width on the page, in pixels
GAP = 78  # where a lane stops short of an object, in ground units
SHIFT = 17  # how far a second message on one pair runs beside the first, in pixels
ROW = 36  # a legend row
LABEL_H = 44
WRAP = 130  # the widest a caption line grows, in pixels: a long one breaks into lines
ARROW = 0.75  # a lane, against its connector file
LINE = 0.4  # a zone's lines, against its frame file


def wrap(text, size):
    """The words of a caption in lines no wider than WRAP."""
    lines, line = [], ""
    for word in text.split():
        try_ = f"{line} {word}".strip()
        if line and text_width(try_, size) > WRAP:
            lines.append(line)
            line = word
        else:
            line = try_
    return [*lines, line] if line else []


def iso(x, y):
    return (x - y) * 0.866 * SCALE, (x + y) * 0.5 * SCALE


def lane(a, b, route):
    """The ground points of a lane between two object centres, stopping short of each."""
    (ax, ay), (bx, by) = a, b
    sx, sy = (bx > ax) - (bx < ax), (by > ay) - (by < ay)
    if ax == bx or ay == by:
        return [(ax + sx * GAP, ay + sy * GAP), (bx - sx * GAP, by - sy * GAP)]
    if route == "yx":
        return [(ax, ay + sy * GAP), (ax, by), (bx - sx * GAP, by)]
    return [(ax + sx * GAP, ay), (bx, ay), (bx, by - sy * GAP)]


def color(item):
    """The dark value of the accent of a step or a zone."""
    if item.get("tone"):
        return assets.color_of(look.TONES[item["tone"]])
    return assets.color_of(item.get("color") or look.KINDS[item.get("kind", "neutral")])


def check(spec):
    for key in ("title", "desc"):
        if not spec.get(key):
            raise ValueError(f"the scene needs a '{key}'")
    if not spec.get("objects"):
        raise ValueError("the scene needs objects")
    ids = [o.get("id") for o in spec["objects"]]
    if len(set(ids)) != len(ids) or None in ids:
        raise ValueError("each object needs its own 'id'")
    for o in spec["objects"]:
        for key in ("asset", "at", "head"):
            if key not in o:
                raise ValueError(f"the object '{o['id']}' needs '{key}'")
        assets.info(o["asset"])
        if o.get("color"):
            assets.color_of(o["color"])
    if not spec.get("steps"):
        raise ValueError("the scene needs steps")
    for i, s in enumerate(spec["steps"], 1):
        for end in ("from", "to"):
            if s.get(end) not in ids:
                raise ValueError(f"step {i}: '{s.get(end)}' is not an object")
        if not s.get("text"):
            raise ValueError(f"step {i} needs 'text'")
        if s.get("kind", "neutral") not in look.KINDS:
            raise ValueError(f"step {i}: unknown kind '{s['kind']}'; use {', '.join(look.KINDS)}")
        if s.get("tone") not in (None, *look.TONES):
            raise ValueError(f"step {i}: tone is one of {', '.join(look.TONES)}")
        if s.get("route", "xy") not in ("xy", "yx"):
            raise ValueError(f"step {i}: route is 'xy' or 'yx'")
        if s.get("end") and s["end"] not in assets.ENDS:
            raise ValueError(f"step {i}: end is one of {', '.join(assets.ENDS)}")
    for z in spec.get("zones", []):
        if z.get("frame") and z["frame"] not in assets.frames():
            raise ValueError(f"a zone's frame is one of {', '.join(assets.frames())}")


def draw(spec, theme):
    check(spec)
    c = THEMES[theme]
    objs = {o["id"]: o for o in spec["objects"]}
    pos = {k: tuple(o["at"][:2]) for k, o in objs.items()}

    # The lanes. A message on a pair that already has one runs beside it.
    seen, total, cache, lanes = {}, {}, {}, []
    for s in spec["steps"]:
        key = frozenset((s["from"], s["to"]))
        total[key] = total.get(key, 0) + 1
    for i, s in enumerate(spec["steps"], 1):
        key = frozenset((s["from"], s["to"]))
        n = seen.get(key, 0)
        seen[key] = n + 1
        ground = lane(pos[s["from"]], pos[s["to"]], s.get("route", "xy"))
        if (s["to"], s["from"]) in cache:
            ground = cache[(s["to"], s["from"])][::-1]  # a reply follows its request back
        cache.setdefault((s["from"], s["to"]), ground)
        pts = [iso(*g) for g in ground]
        mult = [0, 1, -1, 2, -2, 3, -3][min(n, 6)]
        if mult:
            (x0, y0), (x1, y1) = pts[0], pts[1]
            d = math.hypot(x1 - x0, y1 - y0) or 1
            nx, ny = -(y1 - y0) / d, (x1 - x0) / d
            pts = [(x + mult * SHIFT * nx, y + mult * SHIFT * ny) for x, y in pts]
        at = s.get("at", 0.3 if total[key] > 1 and n < 2 else 0.5)
        lanes.append((i, s, pts, at))

    # The page: it grows to hold every object, lane, zone, and label.
    spots = [iso(*pos[k]) for k in pos]
    for z in spec.get("zones", []):
        x0, y0, x1, y1 = z["at"]
        spots += [iso(x0, y0), iso(x1, y1), iso(x0, y1), iso(x1, y0)]
    for _, _, pts, _ in lanes:
        spots += pts
    left, right = min(p[0] for p in spots), max(p[0] for p in spots)
    top, bottom = min(p[1] for p in spots), max(p[1] for p in spots)
    cap = 96 if spec.get("caption") else 30
    heads = {k: wrap(o["head"], 14) for k, o in objs.items()}
    subs = {k: wrap(o.get("sub", ""), 12) for k, o in objs.items()}
    width_of = {
        k: max([text_width(t, 14) for t in heads[k]] + [text_width(t, 12) for t in subs[k]])
        for k in objs
    }
    tall = max(18 * (len(heads[k]) - 1) + 16 * max(len(subs[k]) - 1, 0) for k in objs)
    pad_x = max(150, max(width_of.values()) / 2 + 40)
    cols = 1 if len(lanes) <= 5 else 2
    rows = -(-len(lanes) // cols)
    radius = max(12, math.ceil(text_width(str(len(lanes)), 12) / 2) + 4)
    widest = max(text_width(s["text"], 13) + 34 + 2 * radius for _, s, _, _ in lanes)
    w = max(right - left + 2 * pad_x, cols * widest + 80, 560)
    ox = (w - (right - left)) / 2 - left
    oy = cap + 150 - top
    scene_bottom = bottom + oy + 70 + LABEL_H + tall + 10
    row_height = max(ROW, 2 * radius + 10)
    h = scene_bottom + rows * row_height + 36

    def at_(p):
        return p[0] + ox, p[1] + oy

    out = []
    if spec.get("caption"):
        out.append(
            f'<text x="40" y="48" font-size="13" font-weight="700" letter-spacing="2" '
            f'fill="{c["text"]}">{escape(spec["caption"][0].upper())}</text>'
        )
        out.append(
            f'<text x="40" y="68" font-size="12" fill="{c["sub"]}">{escape(spec["caption"][1])}</text>'
        )

    for z in spec.get("zones", []):
        x0, y0, x1, y1 = z["at"]

        def floor(x, y, x0=x0, y0=y0):
            return at_(iso(x0 + x, y0 + y))

        out.append(
            assets.frame(
                z.get("frame", "frame-rounded-wide"),
                0,
                0,
                x1 - x0,
                y1 - y0,
                color(z),
                z.get("animation", "default"),
                LINE / SCALE,
                floor,
            )
        )
        if z.get("label"):
            ax, ay = at_(iso(x0, y0))
            out.append(
                f'<text x="{ax:.0f}" y="{ay - 12:.0f}" text-anchor="middle" font-size="11" '
                f'font-weight="700" letter-spacing="1.5" fill="{c["sub"]}">{escape(z["label"].upper())}</text>'
            )

    for _, s, pts, _ in lanes:
        out.append(
            assets.connector(
                [at_(q) for q in pts], color(s), s.get("end", "straight-pulse"), None, ARROW
            )
        )

    # Objects, back to front, so a near one covers a far one.
    for k, o in sorted(objs.items(), key=lambda kv: sum(kv[1]["at"][:2])):
        x, y = at_(iso(*pos[k]))
        tint = assets.color_of(o["color"]) if o.get("color") else None
        out.append(
            assets.floor(
                o["asset"], x, y, OBJECT * o.get("size", 1), tint, o.get("animation", "default")
            )
        )
    for k, o in objs.items():
        x, y = at_(iso(*pos[k]))
        wd = width_of[k] + 22
        ht = LABEL_H + 18 * (len(heads[k]) - 1) + 16 * max(len(subs[k]) - 1, 0)
        # A soft backing keeps the words readable over a lane, and lets the floor show through.
        out.append(
            f'<rect x="{x - wd / 2:.1f}" y="{y + 48:.1f}" width="{wd:.0f}" height="{ht}" rx="8" '
            f'fill="{c["page"]}" fill-opacity=".5"/>'
        )
        row = y + 65
        for line in heads[k]:
            out.append(
                f'<text x="{x:.1f}" y="{row:.1f}" text-anchor="middle" font-size="14" '
                f'font-weight="700" fill="{c["text"]}">{escape(line)}</text>'
            )
            row += 18
        for line in subs[k]:
            out.append(
                f'<text x="{x:.1f}" y="{row:.1f}" text-anchor="middle" font-size="12" '
                f'fill="{c["sub"]}">{escape(line)}</text>'
            )
            row += 16

    # Pair the lane and legend in one focus target. A still image retains both numbers.
    fills = "".join(
        f'.scene-step [stroke="{assets.COLORS[key]}"] path{{fill:{fill};stroke-opacity:1}}'
        for key, fill in assets.SURFACES[theme].items()
    )
    out.append(
        f"<style>{fills}"
        ".scene-step{cursor:default}"
        ".scene-step:is(:hover,:focus) path{stroke-width:12}"
        ".scene-step:is(:hover,:focus) text{font-weight:700}"
        ".scene-step:focus{outline:none}"
        "</style>"
    )
    for i, s, pts, at in lanes:
        p = [at_(q) for q in pts]
        length = sum(math.dist(a, b) for a, b in itertools.pairwise(p))
        run, target = 0.0, length * at
        mx, my = p[-1]
        for a, b in itertools.pairwise(p):
            seg = math.dist(a, b)
            if run + seg >= target:
                f = (target - run) / seg if seg else 0
                mx, my = a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f
                break
            run += seg
        column, row = divmod(i - 1, rows)
        lx = 40 + column * (w - 80) / cols
        ly = scene_bottom + (row + 0.5) * row_height
        label = escape(s["text"])
        accessible = quoteattr(f"{i}. {s['text']}")
        out.append(f'<g class="scene-step" data-step="{i}" tabindex="0" aria-label={accessible}>')
        accent = color(s)
        out += number(i, mx, my, c, accent, radius)
        out += number(i, lx + radius, ly, c, accent, radius)
        out.append(
            f'<text x="{lx + 2 * radius + 12:.1f}" y="{ly + 4:.1f}" font-size="13" '
            f'fill="{c["text"]}">{label}</text></g>'
        )
    return look.page(spec, theme, 0, 0, w, h, out)


def number(i, x, y, c, accent, radius):
    """The junction asset has a 47-unit radius in its 192 by 128 view box."""
    scale = radius / 47
    return [
        assets.place(
            "junction",
            x - 96 * scale,
            y - 64 * scale,
            192 * scale,
            accent,
            animation="none",
            line=0.5,
        ),
        (
            f'<text x="{x:.1f}" y="{y + 4:.1f}" text-anchor="middle" font-size="12" font-weight="700" '
            f'fill="{c["text"]}">{i}</text>'
        ),
    ]


# A C4 element on the floor: the asset of its type, unless it names its own.
C4_ASSET = {
    "person": "person",
    "system": "data-center",
    "container": "server",
    "database": "database",
    "queue": "queue",
    "component": "package",
    "node": "virtual-machine",
}
PITCH = 400  # ground units from one C4 cell to the next
PAD = 170  # how far a boundary reaches past its elements, in ground units


def from_c4(spec):
    """A C4 spec as a scene: each element an object, each boundary a zone under its
    elements, and each relation a numbered step, in the order listed. "col" runs down to
    the right and "row" down to the left. A relation with "loop", or from an element to
    itself, has no drawing on a floor, and is refused."""
    from diagram import c4

    c4.check(spec)
    for r in spec.get("relations", []):
        if r.get("loop") or r["from"] == r["to"]:
            raise ValueError(
                f"the relation {r['from']} -> {r['to']} is a loop, and an "
                "isometric drawing has no loops: draw it flat, or leave it out"
            )
    elements = {e["id"]: e for e in spec["elements"]}
    boundaries = {b["id"]: b for b in spec.get("boundaries", [])}

    def kind_of(e):
        if e.get("external"):
            return "neutral"
        return e.get("kind") or ("you" if e["type"] == "person" else "server")

    def depth(b):
        parent = boundaries.get(b.get("parent"))
        return 0 if parent is None else 1 + depth(parent)

    def members(bid):
        inside = [e for e in spec["elements"] if e.get("parent") == bid]
        for b in boundaries.values():
            if b.get("parent") == bid:
                inside += members(b["id"])
        return inside

    deepest = max((depth(b) for b in boundaries.values()), default=0)
    zones = []
    for b in sorted(boundaries.values(), key=depth):
        inside = members(b["id"])
        if not inside:
            continue
        reach = PAD + 70 * (deepest - depth(b))
        xs = [e["col"] * PITCH for e in inside]
        ys = [e["row"] * PITCH for e in inside]
        kinds = {kind_of(e) for e in inside}
        zones.append(
            {
                "at": [min(xs) - reach, min(ys) - reach, max(xs) + reach, max(ys) + reach],
                "kind": b.get("kind") or (kinds.pop() if len(kinds) == 1 else "server"),
                "label": f"{b['name']} [{b['type']}]" if b.get("type") else b["name"],
            }
        )
    objects = [
        {
            "id": e["id"],
            "asset": e.get("asset") or C4_ASSET[e["type"]],
            "at": [e["col"] * PITCH, e["row"] * PITCH],
            "head": e["name"],
            "sub": e.get("description", ""),
        }
        for e in spec["elements"]
    ]
    steps = []
    for r in spec.get("relations", []):
        step = {
            "from": r["from"],
            "to": r["to"],
            "text": r["label"] + (f" ({r['tech']})" if r.get("tech") else ""),
            "kind": kind_of(elements[r["from"]]),
        }
        if r.get("tone"):
            step["tone"] = r["tone"]
        if r.get("route") == "vh":
            step["route"] = "yx"
        steps.append(step)
    return {
        "type": "scene",
        "title": spec["title"],
        "desc": spec["desc"],
        "caption": [f"{c4.LEVELS[spec['level']][0]} diagram", spec["title"]],
        "zones": zones,
        "objects": objects,
        "steps": steps,
    }
