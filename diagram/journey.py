"""An illustrated journey through a process.

{"type":"journey","title":"Release","desc":"Review before merging.",
 "stages":[{"asset":"review-code","head":"Review","sub":"Check the diff"},
           {"asset":"main-branch","head":"Merge","color":"cyan"}],
 "retry":{"from":2,"to":1,"label":"Revise"}}

Use two to six stages. Each needs an asset and a heading. Optional sub is
supporting text. Set projection to flat or isometric (default) on the journey
or on a single stage. The default layout folds five or six stages onto two
rows unless there is a retry. Set layout to "snake" for two rows (4–6 stages)
or "row" for a single line. Optional retry goes backwards using one-based positions.
"""

from html import escape
from textwrap import wrap

from diagram import assets, look


def draw(spec, theme):
    stages = spec.get("stages")
    if not isinstance(stages, list) or not 2 <= len(stages) <= 6:
        raise ValueError("journey needs 2 to 6 stages")
    t = look.THEMES[theme]
    body = []

    def words(x, y, value, size, bold=False):
        body.append(
            f'<text x="{x}" y="{y}" text-anchor="middle" font-size="{size}" '
            f'font-weight="{700 if bold else 400}" fill="{t["text" if bold else "sub"]}">'
            f"{escape(value)}</text>"
        )

    width, gap, margin = 228, 64, 24
    pitch = width + gap
    layout = spec.get("layout", "auto")
    if layout not in ("row", "snake", "auto"):
        raise ValueError("journey layout must be auto, row or snake")
    folded = layout == "snake" or (layout == "auto" and len(stages) > 4 and "retry" not in spec)
    if folded and (len(stages) < 4 or "retry" in spec):
        raise ValueError("snake needs 4 to 6 stages without retry. Use row for a retry.")
    columns = (len(stages) + 1) // 2 if folded else len(stages)
    total = columns * pitch - gap + 2 * margin
    cards = []
    for i, stage in enumerate(stages, 1):
        if (
            not isinstance(stage, dict)
            or any(
                not isinstance(stage.get(k), str) or not stage[k].strip() for k in ("head", "asset")
            )
            or not isinstance(stage.get("sub", ""), str)
        ):
            raise ValueError(f"invalid journey stage {i}")
        name = stage["asset"]
        view = stage.get("projection", spec.get("projection", "isometric"))
        if view not in ("flat", "isometric") or name not in assets.names(view):
            raise ValueError(f"stage {i} needs an available flat or isometric asset")
        color = assets.color_of(stage["color"]) if "color" in stage else assets.accent(name, view)
        cards.append((name, view, color, wrap(stage["head"], 17), wrap(stage.get("sub", ""), 22)))

    nhead = max(len(c[3]) for c in cards)
    bottom = 220 + nhead * 23 + max(len(c[4]) for c in cards) * 19
    for i, (name, view, color, head, sub) in enumerate(cards):
        lower = i >= columns
        col = 2 * columns - i - 1 if lower else i
        dy = bottom - margin + gap if lower else 0
        x = margin + pitch * col
        mid = x + width // 2
        body.append(
            assets.frame(
                "frame-rounded-wide", x - 10, dy + 14, width + 20, bottom - 4, color, line=0.38
            )
        )
        words(x + 25, dy + 50, f"{i + 1:02}", 13, True)
        w, h = assets.size(name, view)
        scale = min(156 / w, 150 / h)
        body.append(
            assets.place(
                name,
                mid - w * scale / 2,
                dy + 115 - h * scale / 2,
                w * scale,
                color,
                projection=view,
                line=0.76,
            )
        )
        for j, line in enumerate(head):
            words(mid, dy + 208 + j * 23, line, 18, True)
        for j, line in enumerate(sub):
            words(mid, dy + 212 + nhead * 23 + j * 19, line, 14)
        if i:
            if i == columns:
                route = [(mid, bottom), (mid, dy + margin)]
            elif lower:
                route = [(x + width + gap, dy + 126), (x + width, dy + 126)]
            else:
                route = [(x - gap, 126), (x, 126)]
            body.append(assets.connector(route, color, scale=0.76))
    height = bottom + dy + margin
    if "retry" in spec:
        r = spec["retry"]
        if (
            not isinstance(r, dict)
            or any(type(r.get(k)) is not int for k in ("from", "to"))
            or not (1 <= r["to"] < r["from"] <= len(cards))
            or not isinstance(r.get("label"), str)
            or not r["label"].strip()
        ):
            raise ValueError("retry needs a later stage, an earlier stage and a label")
        a, b = (margin + (r[k] - 1) * pitch + width // 2 for k in ("from", "to"))
        label = "\n".join(wrap(r["label"], (a - b - 56) // 8))
        h = 20 + label.count("\n") * 14
        y = bottom + 38 + h / 2
        body.append(
            assets.connector(
                [(a, bottom), (a, y), (b, y), (b, bottom)], assets.color_of("pink"), scale=0.7
            )
        )
        body.extend(look.label(label, (a + b) / 2, y, t)[0])
        height = y + h / 2 + margin
    return look.page(spec, theme, 0, 0, total, height, body)
