"""Export standalone, transparent SVGs that follow the viewer's theme."""

import json
from functools import cache
from html import escape
from pathlib import Path

from diagram import assets


@cache
def originals():
    return json.loads((assets.FOLDER / "originals.json").read_text(encoding="utf-8"))


def standalone(name, view):
    original = originals().get(view, {}).get(name)
    if original:
        return original
    w, h = assets.size(name, view)
    light = assets.style("light").split("@keyframes", 1)[0]
    surface = f"surface-{view}-{name}"
    shape = assets.place(name, 0, 0, w, projection=view)
    defs = ""
    if 'class="surface"' in shape:
        defs = (
            f'<defs><linearGradient id="{surface}" x2="85%" y2="100%">'
            '<stop stop-color="#263655"/><stop offset="1" stop-color="#0b1226"/>'
            "</linearGradient></defs>"
        )
        light += "stop:first-child{stop-color:#fff}stop:last-child{stop-color:#d9e7fa}"
        shape = shape.replace('fill="#263655" class="surface"', f'fill="url(#{surface})"')
    return assets.sequence(
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
        f'viewBox="0 0 {w} {h}" role="img">'
        f"<title>{escape(assets.info(name)['purpose'])}</title>{defs}"
        f"<style>{assets.style('dark')}@media (prefers-color-scheme:light){{{light}}}</style>"
        f"{shape}</svg>\n"
    )


def export(folder):
    base = Path(folder)
    rows = [
        "# Diagram assets",
        "",
        "Use an SVG as an image on a matching light or dark page.",
        "Motion follows reduced-motion preferences. The canvas is transparent.",
        "",
        "| Asset | Category | Purpose | Flat | Isometric |",
        "|---|---|---|---|---|",
    ]
    for name, item in sorted(assets.index()["assets"].items()):
        links = []
        for view in ("flat", "isometric"):
            if view not in item:
                links.append("—")
                continue
            path = base / view / f"{name}.svg"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(standalone(name, view), encoding="utf-8")
            w, h = item[view]
            links.append(f"[{w}×{h}]({view}/{name}.svg)")
        rows.append(f"| {name} | {item['category']} | {item['purpose']} | {' | '.join(links)} |")
    (base / "README.md").write_text("\n".join(rows) + "\n", encoding="utf-8")
