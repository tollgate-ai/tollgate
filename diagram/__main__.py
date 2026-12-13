"""python3 -m diagram build <folder> [--check]: draw every spec in <folder>/src/.
python3 -m diagram viewer <light.svg>: write a two-theme HTML viewer beside a diagram.
python3 -m diagram export <folder>: save standalone animated assets and a catalog.
python3 -m diagram assets [--category <name>]: list the assets a spec can name.

A spec with "from" draws another spec of the same folder, with its own keys on
top: {"from": "c4-container.json", "style": "isometric"} draws the container
diagram again, as an isometric scene, and follows every change to it.
"""

import argparse
import json
import sys
from pathlib import Path

from diagram import assets, draw, look


def build(folder: str, check: bool = False, extra: dict | None = None) -> list:
    """Draw <folder>/src/*.json as <folder>/<name>.svg and <name>-dark.svg.

    `extra` maps more names to functions of a theme that return SVG text.
    Return the files that changed, or with check, that would.
    """
    base = Path(folder)
    specs = sorted((base / "src").glob("*.json"))
    if not specs and not extra:
        raise SystemExit(f"No specs in {base / 'src'}. Each diagram is <folder>/src/<name>.json.")
    makers = {}
    for src in specs:
        spec = json.loads(src.read_text())
        if "from" in spec:
            base_file = base / "src" / spec["from"]
            if not base_file.is_file():
                raise ValueError(
                    f"{src.name} draws from {spec['from']}, which is not in {base / 'src'}"
                )
            spec = json.loads(base_file.read_text()) | {
                k: v for k, v in spec.items() if k != "from"
            }
        makers[src.stem] = lambda theme, spec=spec: draw(spec, theme)
    makers.update(extra or {})
    stale = []
    # A drawing whose spec is gone is stale too.
    for svg in base.glob("*.svg"):
        name = svg.stem.removesuffix("-dark")
        if name not in makers:
            stale.append(f"{svg.name} (no spec)")
    for name, make in makers.items():
        for theme, suffix in (("light", ""), ("dark", "-dark")):
            target = base / f"{name}{suffix}.svg"
            text = (
                make(theme).rstrip("\n") + "\n"
            )  # a file ends in a newline, as editors and hooks expect
            if not target.exists() or target.read_text() != text:
                stale.append(target.name)
                if not check:
                    target.write_text(text)
    return stale


def catalog(category: str | None = None) -> str:
    """The assets by category, and what a spec can set on them, as a person reads it."""
    by_hex = {v: k for k, v in assets.COLORS.items()}
    groups = {}
    for name, item in sorted(assets.index()["assets"].items()):
        groups.setdefault(item["category"], []).append((name, item))
    if category and category not in groups:
        raise ValueError(f"no category '{category}'; use one of {', '.join(sorted(groups))}")
    lines = [
        "Every shape, icon, arrow, and frame of a diagram is one of these files.",
        "",
        f"colors      {', '.join(assets.COLORS)}",
        f"kinds       {', '.join(f'{k} ({v})' for k, v in look.KINDS.items())}",
        f"tones       {', '.join(f'{k} ({v})' for k, v in look.TONES.items())}",
        f"animations  {', '.join(assets.ANIMATIONS)}",
        f"themes      {', '.join(assets.THEMES)}",
        f"shapes      {', '.join(look.ROOM)}",
        f"frames      {', '.join(assets.frames())}",
        f"ends        {', '.join(assets.ENDS)}",
        "",
        "name: width x height, projections, color; what it is for",
    ]
    for cat in sorted(groups):
        if category and cat != category:
            continue
        lines += ["", f"[{cat}]"]
        for name, item in groups[cat]:
            ways = " ".join(p for p in assets.PROJECTIONS if p in item)
            w, h = item.get("flat") or item["isometric"]
            color = by_hex.get(item["accent"], item["accent"])
            lines.append(f"  {name}: {w}x{h}, {ways}, {color}; {item['purpose']}")
    return "\n".join(lines) + "\n"


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="python3 -m diagram", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    b = sub.add_parser("build", help="draw every spec in <folder>/src/")
    b.add_argument("folder")
    b.add_argument("--check", action="store_true", help="change nothing; end with 1 if stale")
    a = sub.add_parser("assets", help="list the assets a spec can name")
    a.add_argument("--category", help="list one category only")
    e = sub.add_parser("export", help="write standalone SVGs and README.md to a dedicated folder")
    e.add_argument("folder")
    v = sub.add_parser("viewer", help="write an HTML viewer for a pair of diagrams")
    v.add_argument("svg", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.command == "viewer":
            from diagram.viewer import viewer

            html = viewer(args.svg)
            args.svg.with_suffix(".viewer.html").write_text(html, encoding="utf-8")
            return 0
        if args.command == "assets":
            sys.stdout.write(catalog(args.category))
            return 0
        if args.command == "export":
            from diagram.export import export

            export(args.folder)
            return 0
        stale = build(args.folder, args.check)
    except (ValueError, KeyError) as err:
        # A person reads this: the message, not a traceback.
        what = "list the assets" if args.command == "assets" else "draw the diagrams"
        print(f"Cannot {what}: {err}", file=sys.stderr)
        return 2
    for name in stale:
        print(("out of date: " if args.check else "drew ") + name)
    return 1 if args.check and stale else 0


if __name__ == "__main__":
    sys.exit(main())
