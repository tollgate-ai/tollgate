"""The assets: the only source of what a diagram draws, apart from its words.

The files live in diagram/assets/, written by setup/import_assets.py from the asset pack and
from AWS's Architecture Icons package: flat/<name>.svg (215 designs of the pack, and the AWS
icons as aws-*), isometric/<name>.svg (74 designs with their own depth), and
index.json (the category, accent, purpose, and keywords of each design, and the colours of
the light theme). Every shape, icon, frame, and arrow in every diagram is one of these files,
placed in one of these ways and no other:

- place(): the file at one uniform scale. Its lines keep the width of the file on screen.
- frame(): a frame file stretched to a box. Its straight sides grow and its corners stay round.
- connector(): an arrow along a route, made of the parts of a connector file: the faint line,
  the running dash, the round corner, and the head of the file named for its end.
- floor(): the flat file laid on the floor of an isometric scene, with the relief the pack
  gives a flat design: copies of it in the shadow colour, one unit lower each.

Colours. The files hold the dark theme: five accents, and a navy for surfaces and shadows.
style("light") gives each accent its light colour, by attribute, so one copy of a file serves
both themes. A surface has class="surface", and its fill is solid in both themes.

Motion. A file moves by its own classes: "flow" runs a dash once round its outline in two
seconds, and "blink", "lift", and "spin" move the whole design. sequence() lets the shapes of
a drawing run one after the other. The dash of an arrow runs all the time, on its own.

    from diagram import assets
    assets.names()                        # every design
    assets.place("server", 10, 10, 64)    # the server icon, 64 units wide, at (10, 10)
    assets.style("light")                 # the rules the files need in a theme
"""

import itertools
import json
import math
import re
from functools import cache
from pathlib import Path

FOLDER = Path(__file__).parent / "assets"
THEMES = ("light", "dark")
PROJECTIONS = ("flat", "isometric")
ANIMATIONS = ("default", "none", "blink", "lift", "spin")
# The pack's five accents, by the names a spec uses. The files hold the dark value.
COLORS = {
    "blue": "#38bdf8",
    "purple": "#a78bfa",
    "cyan": "#2dd4bf",
    "orange": "#fb923c",
    "pink": "#f472b6",
}
MARK = "<!--shape-->"  # written where a shape begins, so that sequence() gives it its turn
RUN = 2.0  # seconds a file's dash takes to run once round: the cycle of the files
WAVE = 24.0  # seconds a loop of turns may take at most
RELIEF = 10  # the copies under a flat design on the floor: the pack's default depth
SIDE = math.sqrt(3) / 2


@cache
def index() -> dict:
    return json.loads((FOLDER / "index.json").read_text(encoding="utf-8"))


def names(projection: str | None = None) -> list:
    """Every design, or every design that has a file in the projection."""
    found = index()["assets"]
    return sorted(n for n, a in found.items() if projection is None or projection in a)


def info(name: str) -> dict:
    found = index()["assets"]
    if name not in found:
        raise ValueError(f"no asset '{name}'; list them with: python3 -m diagram assets")
    return found[name]


def size(name: str, projection: str = "flat") -> tuple:
    a = info(name)
    if projection not in a:
        have = ", ".join(p for p in PROJECTIONS if p in a)
        raise ValueError(f"the asset '{name}' has no {projection} file; it has: {have}")
    return tuple(a[projection])


@cache
def drawing(name: str, projection: str = "flat") -> str:
    """What one file draws: the markup inside its <svg> element."""
    size(name, projection)
    text = (FOLDER / projection / f"{name}.svg").read_text(encoding="utf-8")
    return text[text.index(">") + 1 : text.rindex("</svg>")]


def accent(name: str, projection: str = "flat") -> str:
    """The accent the file is drawn in."""
    found = re.search("|".join(COLORS.values()), drawing(name, projection))
    return found[0] if found else COLORS["blue"]


def color_of(value: str) -> str:
    """The dark value of a colour a spec names."""
    if value not in COLORS:
        raise ValueError(f"no colour '{value}'; use one of {', '.join(COLORS)}")
    return COLORS[value]


def paint(markup: str, own: str, color: str | None) -> str:
    """The markup in another accent: every use of its own accent becomes `color`."""
    return markup if not color or color == own else markup.replace(own, color)


# Opaque, role-specific backgrounds for text. Never tint the running dash.
SURFACES = {
    "light": {
        "blue": "#e6f2ff",
        "purple": "#f0eafe",
        "cyan": "#def6f1",
        "orange": "#fff0d9",
        "pink": "#ffe7f1",
    },
    "dark": {
        "blue": "#122c46",
        "purple": "#292343",
        "cyan": "#103330",
        "orange": "#37291d",
        "pink": "#392036",
    },
}
# These files have a closed first contour but no surface in the source pack.
PANELS = {
    "activity",
    "use-case",
    "component",
    "note",
    "class",
    "entity",
    "state",
    "lifeline",
    "stored-data",
    "display",
    "manual-operation",
    "subprocess",
    "off-page",
    "loop-limit",
    "internal-storage",
    "hexagon-tall",
}


def _panel(name, markup):
    """Fill the original contour, including the title band of a lifeline."""
    if name in PANELS and 'class="surface"' not in markup:
        return markup.replace("<path ", '<path class="surface" ', 1)
    return markup


def _finishes(theme):
    rules = []
    for key, fill in SURFACES[theme].items():
        stroke = COLORS[key]
        selector = f'[stroke="{stroke}"]'
        rules.append(f"{selector}>.surface{{fill:{fill};stroke-opacity:.92}}")
        rules.append(f"{selector}>[data-zone]{{fill:{fill};fill-opacity:.46}}")
    # Keep routes legible even if animation is disabled or unsupported.
    rules.append('path[stroke-opacity=".42"],path[stroke-opacity=".35"]{stroke-opacity:.8}')
    return "".join(rules)


def style(theme: str) -> str:
    """The rules every file needs: its colours in the theme, its surface, and its motion."""
    if theme not in THEMES:
        raise ValueError(f"the theme is one of {', '.join(THEMES)}")
    colors = index()["colors"]
    rules = f".surface{{fill:{colors['surface'][theme]}}}"
    if theme == "light":  # the files hold the dark theme
        pairs = {**colors["light"], colors["shadow"]["dark"]: colors["shadow"]["light"]}
        rules += "".join(
            f'[stroke="{a}"]{{stroke:{b}}}[fill="{a}"]{{fill:{b}}}' for a, b in pairs.items()
        )
        # A surface also holds the navy, so its own rule comes again, after the navy's.
        rules += f".surface{{fill:{colors['surface'][theme]}}}"
    return (
        rules
        + _finishes(theme)
        + (
            "@keyframes blink{50%{opacity:.23}}"
            "@keyframes lift{50%{transform:translateY(-4px)}}"
            "@keyframes spin{to{transform:rotate(360deg)}}"
            "@keyframes line{to{stroke-dashoffset:-100}}"
            ".blink{animation:blink 2s ease-in-out infinite}"
            ".lift{animation:lift 2s ease-in-out infinite}"
            ".spin{transform-box:fill-box;transform-origin:center;animation:spin 4s linear infinite}"
            f".line{{animation:line {RUN:g}s linear infinite}}"
            "@media(prefers-reduced-motion:reduce){.blink,.lift,.spin,.line{animation:none}}"
        )
    )


def _moved(markup: str, animation: str) -> str:
    """The markup with the motion a spec asks for: its own, none, or one for the whole design."""
    if animation not in ANIMATIONS:
        raise ValueError(f"no animation '{animation}'; use one of {', '.join(ANIMATIONS)}")
    if animation == "default":
        return markup
    still = re.sub(r' class="(?:flow|blink|lift|spin)"', "", markup)
    # A dash with no motion would sit still on the outline: the file shows its outline alone.
    still = re.sub(r"<path [^>]*pathLength=\"100\"[^>]*/>", "", still)
    return still if animation == "none" else f'<g class="{animation}">{still}</g>'


def _lines(markup: str, factor: float) -> str:
    return re.sub(
        r'stroke-width="([\d.]+)"', lambda m: f'stroke-width="{float(m[1]) * factor:.3g}"', markup
    )


def place(
    name,
    x,
    y,
    width,
    color=None,
    animation="default",
    projection="flat",
    line=None,
):
    """The file at (x, y), scaled to `width`, in `color` (a dark accent value).

    The scale is the same both ways. Its lines are as wide on screen as in the file, or
    `line` times as wide, for an icon that is drawn small."""
    w, _h = size(name, projection)
    s = width / w
    markup = _moved(paint(drawing(name, projection), accent(name, projection), color), animation)
    if projection == "flat":
        markup = _panel(name, markup)
    markup = _lines(markup, (line or 1) / s)
    return (
        f'{MARK}<g data-asset="{name}" transform="translate({x:.1f} {y:.1f}) scale({s:.4f})">'
        f"{markup}</g>"
    )


# Paths: a frame or an arrow is redrawn with each point moved, so its lines keep their width.
_NUMBER = r"-?(?:\d+\.?\d*|\.\d+)(?:e-?\d+)?"


def _absolute(d: str) -> list:
    """The path as commands with absolute points: M, L, Q, C, and Z."""
    out, x, y, x0, y0 = [], 0.0, 0.0, 0.0, 0.0
    for cmd, args in re.findall(r"([MLHVQCZmlhvqcz])([^MLHVQCZmlhvqcz]*)", d):
        n = [float(v) for v in re.findall(_NUMBER, args)]
        rel = cmd.islower()
        cmd = cmd.upper()
        if cmd == "Z":
            out.append(("Z", []))
            x, y = x0, y0
            continue
        if cmd in "HV":
            for v in n:
                if cmd == "H":
                    x = x + v if rel else v
                else:
                    y = y + v if rel else v
                out.append(("L", [(x, y)]))
            continue
        step = {"M": 2, "L": 2, "Q": 4, "C": 6}[cmd]
        for i in range(0, len(n), step):
            pts = [
                (x + n[j], y + n[j + 1]) if rel else (n[j], n[j + 1]) for j in range(i, i + step, 2)
            ]
            kind = "L" if cmd == "M" and i else cmd
            out.append((kind, pts))
            x, y = pts[-1]
            if kind == "M":
                x0, y0 = x, y
    return out


def _path(cmds: list, move) -> str:
    return "".join(
        c + " ".join(f"{px:.1f} {py:.1f}" for px, py in (move(p) for p in pts)) for c, pts in cmds
    )


def frame(name, x, y, width, height, color=None, animation="default", line=1, project=None):
    """A frame file stretched to a box at (x, y): its sides grow, and its corners keep their size.
    Its lines are `line` times as wide as the file's. `project` moves each point once more,
    as a scene lays a frame on its floor, so the lines keep their width there too.

    The file is cut at its middle. What lies right of the cut moves right, and what lies
    below it moves down, so each corner is drawn as the file draws it."""
    w, h = size(name)
    if not name.startswith("frame-"):
        raise ValueError(f"'{name}' is not a frame; the frames are: {', '.join(frames())}")
    if min(width, height) < 80:  # room for the two corners of the file
        raise ValueError(f"a frame is at least 80 by 80; this one is {width:.0f} by {height:.0f}")
    dx, dy = width - w, height - h

    def resize(v, length, delta, split):
        # Moving an entire half keeps corners intact but displaces interior dividers.
        if split:
            return 10 + (v - 10) * (length + delta - 20) / (length - 20)
        return v + (delta if v > length / 2 else 0)

    def move(p):
        px, py = p
        sx = name in {"frame-grid-wide", "frame-columns-wide"}
        sy = name in {"frame-grid-wide", "frame-rows-wide"}
        if name == "frame-grid-wide":
            px = width / 2 if px == w / 2 else resize(px, w, dx, False)
            py = height / 2 if py == h / 2 else resize(py, h, dy, False)
        else:
            px = resize(px, w, dx, sx)
            py = resize(py, h, dy, sy)
        p = x + px, y + py
        return project(*p) if project else p

    markup = _lines(paint(drawing(name), accent(name), color), line)
    if name != "frame-corners-wide":
        markup = markup.replace("<path ", '<path data-zone="true" ', 1)
    markup = re.sub(r' d="([^"]+)"', lambda m: f' d="{_path(_absolute(m[1]), move)}"', markup)
    return f'{MARK}<g data-asset="{name}">{_moved(markup, animation)}</g>'


def _between(stops):
    """A map of one axis through stops of (file, target): straight between two stops, and one
    to one past the last."""

    def move(v):
        (a, ta), (b, tb) = stops[0], stops[-1]
        if v <= a:
            return ta + v - a
        if v >= b:
            return tb + v - b
        for (a, ta), (b, tb) in itertools.pairwise(stops):
            if a <= v <= b:
                return ta + (v - a) * (tb - ta) / (b - a)
        return v

    return move


def stretch(name, xs, ys, color=None, animation="default", line=1):
    """A box file drawn band by band: `xs` and `ys` are stops of (file, target) on each axis,
    so each band of the file, such as a compartment of "class", gets its own size. Its lines
    are `line` times as wide as the file's. Only a file of straight lines keeps its look."""
    mx, my = _between(xs), _between(ys)

    def move(p):
        return mx(p[0]), my(p[1])

    markup = _lines(paint(_panel(name, drawing(name)), accent(name), color), line)
    markup = re.sub(r' d="([^"]+)"', lambda m: f' d="{_path(_absolute(m[1]), move)}"', markup)
    return f'{MARK}<g data-asset="{name}">{_moved(markup, animation)}</g>'


def inset(name: str) -> float:
    """How far in from the edge of a frame file its innermost outline runs: 10 for most
    frames, more for one with a second outline inside, such as frame-double-wide."""
    w, h = size(name)
    out = 0.0
    for d in re.findall(r' d="([^"]+)"', drawing(name)):
        pts = [p for _, ps in _absolute(d) for p in ps]
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        if max(xs) - min(xs) > w / 2 and max(ys) - min(ys) > h / 2:
            out = max(out, min(xs), min(ys))
    return out


def frames() -> list:
    return [n for n in names("flat") if n.startswith("frame-")]


# The arrow ends: each is a file whose line runs along y=32 to x=292 and ends in its head.
ENDS = (
    "straight-pulse",
    "directed",
    "message",
    "reply",
    "association",
    "inheritance",
    "realization",
    "dependency",
    "composition",
    "aggregation",
    "one",
    "zero-or-one",
    "one-or-many",
    "zero-or-many",
)
CORNER = 16  # the radius of the round corner of elbow-pulse


@cache
def _end(name: str) -> tuple:
    """The parts of an end file: its lines (attributes, how far short of the tip the line
    stops), and its head, as paths around the tip, pointing along +x."""
    if name not in ENDS:
        raise ValueError(f"no arrow end '{name}'; use one of {', '.join(ENDS)}")
    markup = drawing(name)
    group = re.search(r"<g ([^>]*)>", markup)[1]
    tip = (304, 64) if name == "straight-pulse" else (292, 32)
    lines, head = [], []
    for tag in re.findall(r"<path [^>]*/>", markup):
        d = re.search(r' d="([^"]+)"', tag)[1]
        attrs = re.sub(r' d="[^"]+"', "", tag[len("<path") : -2]).strip()
        cmds = _absolute(d)
        if len(cmds) == 2 and abs(cmds[0][1][0][1] - tip[1]) < 0.1 and cmds[0][1][0][0] < 40:
            lines.append((attrs, tip[0] - cmds[1][1][0][0]))
        else:
            head.append(
                (attrs, [(c, [(px - tip[0], py - tip[1]) for px, py in pts]) for c, pts in cmds])
            )
    return group, lines, head


def _rounded(points: list, radius: float) -> str:
    d = f"M{points[0][0]:.1f} {points[0][1]:.1f}"
    for (x0, y0), (x1, y1), (x2, y2) in zip(points, points[1:], points[2:]):
        r = min(radius, math.dist((x0, y0), (x1, y1)) / 2, math.dist((x1, y1), (x2, y2)) / 2)
        a = math.atan2(y1 - y0, x1 - x0)
        b = math.atan2(y2 - y1, x2 - x1)
        d += f"L{x1 - r * math.cos(a):.1f} {y1 - r * math.sin(a):.1f}"
        d += f"Q{x1:.1f} {y1:.1f} {x1 + r * math.cos(b):.1f} {y1 + r * math.sin(b):.1f}"
    return d + f"L{points[-1][0]:.1f} {points[-1][1]:.1f}"


def connector(points, color, end="straight-pulse", start=None, scale=0.5):
    """An arrow along `points`, made of the parts of the file `end`, at `scale` of its size.

    The lines of the file run along the route, with its round corners; the line stops short
    of the tip as the file's does, and the file's head sits on the tip, turned to the last
    step of the route. `start` puts a second file's head at the first point."""
    group, lines, _head = _end(end)
    group = paint(group, accent(end), color)

    def tip_parts(pts, file):
        (ax, ay), (bx, by) = pts[-2], pts[-1]
        angle = math.atan2(by - ay, bx - ax)
        _g, _, parts = _end(file)
        out = []
        for attrs, cmds in parts:

            def move(p, angle=angle, bx=bx, by=by):
                px, py = p[0] * scale, p[1] * scale
                c, s = math.cos(angle), math.sin(angle)
                return bx + px * c - py * s, by + px * s + py * c

            attrs = paint(attrs, accent(file), color)
            out.append(f'<path d="{_path(cmds, move)}" {_lines(attrs, scale)}/>')
        return out

    def shorten(pts, by):
        (ax, ay), (bx, by_) = pts[-2], pts[-1]
        length = math.dist((ax, ay), (bx, by_)) or 1
        k = max(length - by, 0) / length
        return [*pts[:-1], (ax + (bx - ax) * k, ay + (by_ - ay) * k)]

    out = []
    for attrs, short in lines:
        route = shorten(points, short * scale)
        if start:
            route = shorten(route[::-1], _end(start)[1][0][1] * scale)[::-1]
        attrs = _lines(paint(attrs, accent(end), color), scale)
        attrs = attrs.replace('class="flow"', 'class="line"')
        out.append(f'<path d="{_rounded(route, CORNER * scale)}" {attrs}/>')
    out += tip_parts(points, end)
    if start:
        out += tip_parts(points[::-1], start)
    return f'<g data-asset="{end}" {_lines(group, scale)}>{"".join(out)}</g>'


def for_theme(spec, theme: str):
    """The spec with each AWS icon in the version AWS drew for the theme's page.

    AWS draws some icons twice: `-light` for a light page, `-dark` for a dark one, and
    some only as a plain name and `-dark`. A spec names either; each theme gets its own."""
    found = index()["assets"]

    def swap(value):
        if isinstance(value, dict):
            return {k: swap(v) for k, v in value.items()}
        if isinstance(value, list):
            return [swap(v) for v in value]
        if not isinstance(value, str) or found.get(value, {}).get("source") != "aws":
            return value
        base = re.sub(r"-(light|dark)$", "", value)
        wanted = [f"{base}-dark"] if theme == "dark" else [f"{base}-light", base]
        return next((n for n in wanted if n in found), value)

    return swap(spec)


def floor(name, x, y, width, color=None, animation="default"):
    """A design on the floor of an isometric scene, centred on (x, y).

    A design with an isometric file stands there as that file. A flat design lies on the
    floor, with the pack's relief under it: copies in the shadow colour, one unit lower each.
    An AWS icon never lies on the floor: AWS's guidelines forbid a skewed icon."""
    if info(name).get("source") == "aws":
        raise ValueError(
            f"the AWS icon '{name}' is drawn flat only: AWS's guidelines forbid a skewed icon. "
            "Use it as the shape of a node in a flow or a C4 diagram"
        )
    if "isometric" in info(name):
        w, h = size(name, "isometric")
        return place(
            name,
            x - width / 2,
            y - width * h / w + width * 0.27,
            width,
            color,
            animation,
            "isometric",
        )
    w, h = size(name)
    # A flat design fills about two thirds of its file, an isometric one nearly all of it.
    s = 1.5 * width / (SIDE * (w + h))
    markup = _moved(paint(drawing(name), accent(name), color), animation)
    markup = _lines(markup, 1 / s)
    matrix = f"matrix({SIDE * s:.4f} {0.5 * s:.4f} {-SIDE * s:.4f} {0.5 * s:.4f} {x:.1f} {y - 0.5 * s * (w + h) / 2:.1f})"
    shadow = index()["colors"]["shadow"]["dark"]
    under = re.sub(r' class="(?:flow|blink|lift|spin|surface)"', "", markup)
    # The relief is the outline alone: a still copy of the running dash would show as a mark.
    under = re.sub(r'<path [^>]*pathLength="100"[^>]*/>', "", under)
    under = re.sub("|".join(COLORS.values()), shadow, under)
    relief = "".join(
        f'<g transform="translate(0 {k})"><g transform="{matrix}">{under}</g></g>'
        for k in range(RELIEF, 0, -1)
    )
    return f'{MARK}<g data-asset="{name}">{relief}<g transform="{matrix}">{markup}</g></g>'


def sequence(svg: str) -> str:
    """Let the shapes of a drawing run their dash one after the other, not all at once.

    Each file's dash (class "flow") runs once round its outline in two seconds. With many
    shapes in view, many dashes that move at once tire the eye, so each shape takes its turn
    in the order of the drawing and runs the dash of its file, as the file does. The dash is
    hidden between turns, so a still picture has none, and less motion asked means none.

    A shape is every dash from one MARK to the next; the marks are taken out. A frame that
    was stretched has a dash longer than its file's, and runs at the same pace."""
    # A file whose dashed line is its "flow", with no dash laid over it, such as "dependency"
    # or "frame-dashed-wide", runs that line all the time, as an arrow's line does: hidden
    # between turns, the file would lose its line.
    svg = re.sub(
        r'<path (?![^<>]*pathLength)[^<>]*class="flow"[^<>]*>',
        lambda m: m[0].replace('class="flow"', 'class="line"'),
        svg,
    )
    marks, turns = [], 0
    for m in re.finditer(f'{MARK}|class="flow"', svg):
        if m[0] == MARK:
            turns += 1
        else:
            marks.append(max(turns - 1, 0))
    svg = svg.replace(MARK, "")
    if not marks:
        return svg
    turns = max(turns, 1)
    step = min(RUN, WAVE / turns)  # many shapes overlap in a wave, to keep the loop short
    total = max(turns * step, 2 * RUN)
    it = iter(marks)

    def own(m):
        tag, i = m[0], next(it)
        return tag.replace(
            'class="flow"',
            f'class="run" style="animation-delay:-{(total - i * step) % total:.2f}s"',
        )

    out = re.sub(r'<[a-z]+ [^<>]*class="flow"[^<>]*>', own, svg)
    win = 100 * RUN / total
    css = (
        f".run{{opacity:0;animation:run {total:g}s linear infinite}}"
        f"@keyframes run{{0%{{opacity:1;stroke-dashoffset:0}}{win:.3f}%{{opacity:1;stroke-dashoffset:-100}}"
        f"{win + 0.001:.3f}%{{opacity:0}}100%{{opacity:0}}}}"
        "@media(prefers-reduced-motion:reduce){.run{animation:none}}"
    )
    return out.replace("</svg>", f"<style>{css}</style>\n</svg>")
