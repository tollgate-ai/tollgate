"""What every flat diagram shares: its colours, its type, and its nodes.

A node is an asset with words. A shape that has room for words holds them inside: the
flowchart shapes and the UML shapes that are boxes. Any other asset, such as "actor",
"server", or "database", stands over its words, the way the pack shows its icons with a
caption. Every node of one shape in a diagram has the same size: the shape is scaled the same
both ways until the longest words of that shape fit inside it.

The words are never drawn in an accent: an accent marks a line, and the words keep the
contrast of the text colours. A node's accent comes from its "kind", or its "color".
"""

from xml.sax.saxutils import escape

from diagram import assets

MONO = (
    "ui-monospace, SFMono-Regular, 'JetBrains Mono', 'Cascadia Mono', Menlo, Consolas, "
    "'Liberation Mono', monospace"
)
TITLE, SUB, EYEBROW, LABEL = 14, 12, 10.5, 11
ICON = 20  # the icon over a node's title
CAPTION = 72  # the width of an asset that stands over its words

# The page and the words. The lines are the assets' own colours, set by assets.style().
THEMES = {
    "light": {"page": "#ffffff", "text": "#15283f", "sub": "#405470", "rule": "#b6c6db"},
    "dark": {"page": "#0d1117", "text": "#f0f6fc", "sub": "#c2cee1", "rule": "#526685"},
}
# Who acts, as an accent of the assets.
KINDS = {
    "you": "blue",
    "ai": "purple",
    "server": "cyan",
    "check": "orange",
    "advisor": "pink",
    "neutral": "blue",
}
KIND_NAMES = {"you": "YOU", "ai": "AI", "server": "SERVER", "check": "CHECK", "advisor": "ADVISOR"}
FOR_KIND = {
    "you": "person",
    "ai": "agent",
    "server": "server",
    "check": "success",
    "advisor": "chat",
}
TONES = {"pass": "cyan", "fail": "pink"}  # an arrow that passes, or fails

# The shapes that hold words, and the room inside each, in the units of its file:
# left, top, right, bottom. Read from the outline of each file.
ROOM = {
    "process": (24, 26, 168, 102),
    "terminal": (40, 28, 152, 100),
    "decision": (50, 38, 142, 90),
    "data": (40, 26, 152, 102),
    "document": (26, 22, 166, 86),
    "stored-data": (36, 24, 138, 104),
    "subprocess": (36, 26, 156, 102),
    "delay": (24, 26, 150, 102),
    "manual-operation": (44, 26, 148, 102),
    "manual": (24, 44, 168, 104),
    "display": (44, 24, 148, 104),
    "preparation": (44, 26, 148, 102),
    "internal-storage": (46, 44, 170, 108),
    "loop-limit": (24, 42, 168, 108),
    "off-page": (44, 18, 148, 76),
    "hexagon-tall": (52, 40, 140, 88),
    "activity": (26, 30, 166, 98),
    "use-case": (40, 32, 152, 96),
    "component": (58, 22, 166, 106),
    "note": (34, 46, 158, 112),
}


def text_width(s, size, spacing=0.0):
    """Monospace: every character is 0.6 of the font size wide."""
    return len(s) * (size * 0.6 + spacing)


def accent(n):
    """The dark value of a node's accent: its colour, or its kind's."""
    return assets.color_of(n.get("color") or KINDS[n.get("kind", "neutral")])


def eyebrow(n):
    if n.get("tag"):
        return n["tag"]
    name = n.get("kind_name") or KIND_NAMES.get(n.get("kind"), "")
    if n.get("step") is not None:
        return f"STEP {n['step']}" + (f" · {name}" if name else "")
    return name


def words_size(n, icon=True):
    """The width and height of a node's words, with the icon row over them."""
    title, *sub = n["text"].split("\n")
    head = (ICON + 6 if icon else 0) + text_width(eyebrow(n), EYEBROW, 1.2)
    w = max(head, text_width(title, TITLE), *(text_width(s, SUB) for s in sub))
    rows = ICON + 8 if icon or eyebrow(n) else 0
    return w, rows + 16 + 17 * len(sub)


def scales(nodes):
    """One scale for each shape that holds words: the smallest at which every node of
    that shape fits its words."""
    out = {}
    for n in nodes:
        shape = n.get("shape", "process")
        if shape in ROOM:
            left, top, right, bottom = ROOM[shape]
            w, h = words_size(n)
            need = max(w / (right - left), h / (bottom - top), 0.8)
            out[shape] = max(out.get(shape, 0), need)
    return out


def size(n, scale):
    """The width and height of a node: its shape at the diagram's scale, or an asset over words."""
    shape = n.get("shape", "process")
    if shape in ROOM:
        w, h = assets.size(shape)
        return w * scale[shape], h * scale[shape]
    w, h = assets.size(shape)
    aw = CAPTION * w / 128
    tw, th = words_size(n, icon=False)
    return max(aw, tw), aw * h / w + 10 + th


def check(n, where):
    shape = n.get("shape", "process")
    assets.info(shape)
    if n.get("kind", "neutral") not in KINDS:
        raise ValueError(f"{where}: kind must be one of {', '.join(KINDS)}")
    if n.get("color"):
        assets.color_of(n["color"])
    if n.get("icon"):
        assets.size(n["icon"])


def glyph(name, x, y, width, color, motion="default"):
    """Use the visible glyph, not the full whitespace of a 128-unit icon tile."""
    w, h = assets.size(name)
    if (w, h) != (128, 128):
        return assets.place(name, x, y, width, color, motion, line=0.5)
    # The 24-unit designs already have a 4x transform in their source.
    small = "scale(4)" in assets.drawing(name)
    extent = width * (1.14 if small else 1.52)
    off = (extent - width) / 2
    return assets.place(name, x - off, y - off, extent, color, motion, line=0.39 if small else 0.48)


def words(n, x, y, t, anchor="middle", icon=None, color=None):
    """The icon row, the title, and the lines under it, from the top at y, around x."""
    title, *sub = n["text"].split("\n")
    out, brow = [], eyebrow(n)
    if icon or brow:
        head = (ICON + 6 if icon else 0) + text_width(brow, EYEBROW, 1.2)
        hx = x - head / 2 if anchor == "middle" else x
        if icon:
            out.append(
                glyph(icon, hx, y, ICON, color, n.get("animation", "default"))
            )
        if brow:
            out.append(
                f'<text x="{hx + (ICON + 6 if icon else 0):.1f}" y="{y + 14:.1f}" '
                f'font-size="{EYEBROW}" font-weight="700" letter-spacing="1.2" '
                f'fill="{t["sub"]}">{escape(brow)}</text>'
            )
        y += ICON + 8
    out.append(
        f'<text x="{x:.1f}" y="{y + 13:.1f}" text-anchor="{anchor}" font-size="{TITLE}" '
        f'font-weight="700" fill="{t["text"]}">{escape(title)}</text>'
    )
    for j, s in enumerate(sub):
        out.append(
            f'<text x="{x:.1f}" y="{y + 31 + 17 * j:.1f}" text-anchor="{anchor}" '
            f'font-size="{SUB}" fill="{t["sub"]}">{escape(s)}</text>'
        )
    return out


def node(n, box, t):
    """A node in its box (left, top, right, bottom): the asset, and the words."""
    left, top, right, _bottom = box
    shape = n.get("shape", "process")
    color = accent(n)
    motion = n.get("animation", "default")
    if shape in ROOM:
        w, _ = assets.size(shape)
        s = (right - left) / w
        out = [assets.place(shape, left, top, right - left, color, motion)]
        rl, rt, rr, rb = ROOM[shape]
        _, h = words_size(n)
        icon = n.get("icon") or FOR_KIND.get(n.get("kind"))
        cy = top + s * (rt + rb) / 2
        out += words(n, left + s * (rl + rr) / 2, cy - h / 2, t, icon=icon, color=color)
        return out
    w, h = assets.size(shape)
    aw = CAPTION * w / 128
    cx = (left + right) / 2
    out = [assets.place(shape, cx - aw / 2, top, aw, color, motion)]
    return out + words(n, cx, top + aw * h / w + 10, t)


def label(text, x, y, t):
    """The words on an arrow, on a patch of the page, centred on (x, y)."""
    lines = text.split("\n")
    w = max(text_width(s, LABEL) for s in lines) + 14
    h = 20 + 14 * (len(lines) - 1)
    out = [
        (
            f'<rect x="{x - w / 2:.1f}" y="{y - h / 2:.1f}" width="{w:.1f}" height="{h}" rx="3" '
            f'fill="{t["page"]}" fill-opacity=".97"/>'
        )
    ]
    for j, line in enumerate(lines):
        out.append(
            f'<text x="{x:.1f}" y="{y - h / 2 + 13.8 + 14 * j:.1f}" text-anchor="middle" '
            f'font-size="{LABEL}" fill="{t["sub"]}">{escape(line)}</text>'
        )
    return out, (w, h)


def page(spec, theme, x0, y0, w, h, body):
    """The whole drawing: its title and description, the page, and the rules of the assets."""
    t = THEMES[theme]
    return assets.sequence(
        "\n".join(
            [
                (
                    f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{x0:.0f} {y0:.0f} {w:.0f} {h:.0f}" '
                    f'width="{w:.0f}" height="{h:.0f}" role="img" aria-labelledby="title desc" '
                    f'font-family="{MONO}">'
                ),
                f'<title id="title">{escape(spec["title"])}</title>',
                f'<desc id="desc">{escape(spec["desc"])}</desc>',
                f"<style>{assets.style(theme)}</style>",
                f'<rect x="{x0:.0f}" y="{y0:.0f}" width="{w:.0f}" height="{h:.0f}" fill="{t["page"]}"/>',
                *body,
                "</svg>",
            ]
        )
        + "\n"
    )
