"""Import the asset pack into diagram/assets/: one file for each design, and an index.

    python3 -I setup/import_assets.py <pack folder>

The compact standalone folder holds basic/ and isometric/. It uses the current index for descriptions.
The component pack folder holds svg/basic/<Category>/<name>.svg, svg/isometric/<Category>/<name>.svg,
and manifest.json. Each file is a whole SVG with a gradient and a style block that are
named for that one file. The engine places many files in one drawing, so this script keeps
only the drawing of each file, with the parts that change by theme marked by class:

- The surface, filled with the file's gradient, becomes a solid fill with class="surface".
- The motion classes lose the file's prefix: flow, blink, lift, spin.
- The light colours of the file's style go into the index, as one map for every file.

Tollgate's own files fill what the pack lacks: the ER entity and its crow's foot ends, the
UML initial and final states, and the activation on a lifeline. They live in
setup/own_assets/, drawn by the pack's rules: the same sizes, a stroke of 3 with round ends,
a faint outline and the same outline as a running dash ("flow", pathLength 100), and a solid
"surface" where a shape is filled. They go into the same index, so a spec names them as any
other asset. A name the pack already has is an error.

The script runs again on a new pack and writes the same folder: it is the only way the
assets change."""

import json
import re
import shutil
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "diagram" / "assets"
OWN = Path(__file__).resolve().parent / "own_assets"
SURFACE = "#263655"  # the top of the file's gradient in the dark theme


def drawing(text: str) -> str:
    """The drawing of one file: what is under its style block, with the file's names taken out."""
    body = text[text.index("</style>") + len("</style>") : text.rindex("</svg>")]
    body = body.strip()
    if body.startswith('<g class="art">') and body.endswith("</g>"):
        body = body[len('<g class="art">') : -4]
    body = re.sub(r'<rect class="mount"[^>]*/>', "", body)
    body = re.sub(r"<defs>.*?</defs>", "", body, flags=re.DOTALL)
    body = re.sub(r'class="[\w-]+[-_](flow|blink|lift|spin)"', r'class="\1"', body)
    body = re.sub(r'fill="url\(#[\w-]+[-_]surface\)"', f'fill="{SURFACE}" class="surface"', body)
    if re.search(
        r"url\(|href=|<use|<script|<image|<foreignObject|\son\w+\s*=", body, re.IGNORECASE
    ):
        raise ValueError("expected a local vector drawing")
    ET.fromstring("<svg>" + body + "</svg>")
    return body


def light_colors(text: str) -> dict:
    """The light colour of each dark colour, from the file's own style block."""
    found = dict(re.findall(r'\[stroke="(#[0-9a-f]{6})"\]\{stroke:(#[0-9a-f]{6})\}', text))
    found.pop(SURFACE, None)  # the depth colour: in the index as "shadow"
    return found


def main(pack: Path) -> int:
    folder = pack / "svg" if (pack / "svg").is_dir() else pack
    if not all((folder / name).is_dir() for name in ("basic", "isometric")):
        raise ValueError("expected the compact basic and isometric folders")
    if (pack / "manifest.json").exists():
        manifest = json.loads((pack / "manifest.json").read_text(encoding="utf-8"))
    else:
        manifest = json.loads((OUT / "index.json").read_text(encoding="utf-8"))["assets"]
    with tempfile.TemporaryDirectory(dir=OUT.parent) as tmp:
        stage = Path(tmp) / "assets"
        build(folder, manifest, stage)
        if (OUT / "index.json").exists():
            for view in ("flat", "isometric"):
                for old in (OUT / view).glob("*.svg"):
                    if not (stage / view / old.name).exists():
                        raise ValueError(f"incomplete pack, missing {view}/{old.name}")
        previous = Path(tmp) / "previous"
        if OUT.exists():
            OUT.rename(previous)
        try:
            stage.rename(OUT)
        except OSError:
            if previous.exists():
                previous.rename(OUT)
            raise
    print(f"imported assets into {OUT}")
    return 0


def build(pack, manifest, target):
    index, light = {}, {}
    originals = {"flat": {}, "isometric": {}}
    own = json.loads((OWN / "index.json").read_text(encoding="utf-8"))
    for projection, folder in (("flat", "basic"), ("isometric", "isometric")):
        for src in sorted((pack / folder).glob("*/*.svg")):
            text = src.read_text(encoding="utf-8")
            w, h = (int(re.search(f'{k}="(\\d+)"', text)[1]) for k in ("width", "height"))
            name, category = src.stem, src.parent.name
            if (
                name in own
                and category == "Tollgate"
                and manifest.get(name, {}).get("source") == "tollgate"
            ):
                # A combined export includes the local designs. Keep local sources authoritative.
                continue
            if name not in manifest:
                raise ValueError(f"{src.name} is not in manifest.json")
            dest = target / projection / f"{name}.svg"
            dest.parent.mkdir(parents=True, exist_ok=True)
            if dest.exists():
                raise ValueError(f"duplicate asset {name} in {projection}")
            dest.write_text(
                f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
                f'viewBox="0 0 {w} {h}">{drawing(text)}</svg>\n',
                encoding="utf-8",
            )
            originals[projection][name] = text
            light.update(light_colors(text))
            entry = index.setdefault(
                name,
                {
                    "category": category.lower(),
                    "accent": manifest[name]["accent"],
                    "purpose": manifest[name]["purpose"],
                    "keywords": manifest[name]["keywords"],
                },
            )
            entry[projection] = [w, h]
    if len(light) != 5 or not all("flat" in value for value in index.values()):
        raise ValueError("expected the five accents and a flat file for every asset")
    for name, entry in own.items():
        if name in index:
            raise ValueError(f"the pack already has '{name}'")
        index[name] = {**entry, "source": "tollgate"}
        for projection in ("flat", "isometric"):
            source = OWN / projection / f"{name}.svg"
            if projection == "isometric" and not source.exists():
                continue
            root = ET.parse(source).getroot()
            index[name][projection] = [int(root.get(k)) for k in ("width", "height")]
            shutil.copyfile(source, target / projection / source.name)
    (target / "originals.json").write_text(
        json.dumps(originals, sort_keys=True, indent=1) + "\n", encoding="utf-8"
    )
    shared = {
        "surface": {"dark": SURFACE, "light": "#ffffff"},
        "shadow": {"dark": SURFACE, "light": "#bdcee6"},
        "light": dict(sorted(light.items())),
    }
    (target / "index.json").write_text(
        json.dumps({"colors": shared, "assets": index}, indent=1, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__.splitlines()[2].strip())
    sys.exit(main(Path(sys.argv[1]).expanduser()))
