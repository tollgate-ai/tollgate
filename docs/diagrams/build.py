"""Draw the project's diagrams as SVG, one light and one dark file for each.

    python3 docs/diagrams/build.py          # draw every diagram
    python3 docs/diagrams/build.py --check  # end with 1 if a drawn file is out of date

Two kinds of diagram:
- Written: a spec in docs/diagrams/src/<name>.json: a flow, a sequence, a state
  machine, a C4 diagram, a use case diagram, a class or ER diagram, or a scene.
  The formats are in diagram/__init__.py, diagram/flow.py, diagram/sequence.py,
  diagram/state.py, diagram/c4.py, diagram/usecase.py, and diagram/model.py.
- Art: a picture drawn in its own code: the sheet of every asset.
"""

import argparse
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent

__all__ = ["build"]


def assets_sheet(theme: str, projection="flat") -> str:
    """Every selected asset, by category, with its name under it: the reference for writers.

    The AWS icons are left out: there are hundreds. `python3 -m diagram assets --category aws`
    lists them."""
    from xml.sax.saxutils import escape

    from diagram import assets, look

    c = look.THEMES[theme]
    groups = {}
    for name, item in sorted(assets.index()["assets"].items()):
        if projection in item and item.get("source") != "aws":
            groups.setdefault(item["category"], []).append(name)
    per_row, cw, ch, pad, head = 8, 136, 118, 24, 34
    body, y = [], pad
    for category in sorted(groups):
        body.append(
            f'<text x="{pad}" y="{y + 20}" font-size="{look.TITLE}" font-weight="700" '
            f'fill="{c["text"]}">{escape(category)}</text>'
        )
        y += head
        for i, name in enumerate(groups[category]):
            x, top = pad + (i % per_row) * cw, y + (i // per_row) * ch
            w, h = assets.size(name, projection)
            width = min(cw - 24, 72 * w / 128, 80 * w / h)
            body.append(
                assets.place(
                    name,
                    x + (cw - width) / 2,
                    top + (80 - width * h / w) / 2,
                    width,
                    projection=projection,
                    line=0.6,
                )
            )
            size = look.LABEL if len(name) < 18 else 9
            body.append(
                f'<text x="{x + cw / 2}" y="{top + 98}" text-anchor="middle" font-size="{size}" '
                f'fill="{c["sub"]}">{escape(name)}</text>'
            )
        y += -(-len(groups[category]) // per_row) * ch + 8
    spec = {
        "title": "The assets",
        "desc": f"Every {projection} asset a diagram can draw, by category, with its name: "
        f"{', '.join(n for names in groups.values() for n in names)}.",
    }
    return look.page(spec, theme, 0, 0, per_row * cw + 2 * pad, y + pad, body)


def build(check=False) -> list:
    """Draw every diagram: the specs in src/ and the art."""
    # The project root and this folder go on the path here, so that the imports
    # below find the diagram package when this file runs as a script.
    for folder in (HERE, ROOT):
        if str(folder) not in sys.path:
            sys.path.insert(0, str(folder))
    from diagram.__main__ import build as build_folder

    # Drawn by hand in code, not from a spec.
    art = {"assets": assets_sheet, "assets-isometric": lambda t: assets_sheet(t, "isometric")}
    return build_folder(str(HERE), check, art)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--check", action="store_true", help="change nothing; end with 1 if stale")
    args = parser.parse_args(argv)
    stale = build(args.check)
    for name in stale:
        print(("out of date: " if args.check else "drew ") + name)
    return 1 if args.check and stale else 0


if __name__ == "__main__":
    sys.exit(main())
