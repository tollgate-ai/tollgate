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
assets change.

    python3 -I setup/import_assets.py --aws <Icon-package zip>

The AWS Architecture Icons come from AWS's own package, the zip on
aws.amazon.com/architecture/icons. This form replaces the aws-* designs and leaves every other
design as it is, and an import of the pack keeps them. The icons stay as AWS draws them: the
script keeps each file's drawing and its colours, and takes out only its ids, its title, and a
clip that covers the whole file. It takes one size of each design:

- aws-<service>: the 64 service icons, such as aws-transit-gateway (category "aws").
- aws-res-<resource>: the 48 resource icons, such as aws-res-vpc-nat-gateway ("aws-resource").
- aws-group-<group>: the 32 group icons, such as aws-group-virtual-private-cloud-vpc
  ("aws-group").
- aws-cat-<category>: the 64 category icons, such as aws-cat-networking-content-delivery
  ("aws-category").

A design with a light and a dark file keeps both, as <name>-light and <name>-dark. A file with
any other clip, gradient, link, or script is left out, and the script names it."""

import io
import json
import re
import shutil
import sys
import tempfile
import xml.etree.ElementTree as ET
import zipfile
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
        kept = keep_aws(stage)
        if (OUT / "index.json").exists():
            for view in ("flat", "isometric"):
                for old in (OUT / view).glob("*.svg"):
                    if old.stem not in kept and not (stage / view / old.name).exists():
                        raise ValueError(f"incomplete pack, missing {view}/{old.name}")
        swap(stage, Path(tmp) / "previous")
    print(f"imported assets into {OUT}")
    return 0


def swap(stage: Path, previous: Path) -> None:
    """Put the staged folder in place of the assets, and the old folder back if that fails."""
    if OUT.exists():
        OUT.rename(previous)
    try:
        stage.rename(OUT)
    except OSError:
        if previous.exists():
            previous.rename(OUT)
        raise


def keep_aws(stage: Path) -> set:
    """Copy the AWS designs of the current assets into a staged import of the pack."""
    if not (OUT / "index.json").exists():
        return set()
    current = json.loads((OUT / "index.json").read_text(encoding="utf-8"))["assets"]
    mine = {n: v for n, v in current.items() if v.get("source") == "aws"}
    index = json.loads((stage / "index.json").read_text(encoding="utf-8"))
    for name, entry in mine.items():
        if name in index["assets"]:
            raise ValueError(f"the pack already has '{name}'")
        index["assets"][name] = entry
        shutil.copyfile(OUT / "flat" / f"{name}.svg", stage / "flat" / f"{name}.svg")
    (stage / "index.json").write_text(
        json.dumps(index, indent=1, sort_keys=True) + "\n", encoding="utf-8"
    )
    return set(mine)


# The four families of the AWS package: the folder a file is in, the size kept, the prefix of
# the design's name, and its category.
AWS_FAMILIES = (
    (re.compile(r"Architecture-Service-Icons_\d+/Arch_[^/]+/64/Arch_(.+?)()_64\.svg"), "", "aws"),
    (
        re.compile(
            r"Resource-Icons_\d+/Res_[^/]+/(?:Res_48_\w+/)?Res_(.+?)_48(_Light|_Dark)?\.svg"
        ),
        "res-",
        "aws-resource",
    ),
    (re.compile(r"Architecture-Group-Icons_\d+/(.+?)_32(_Dark)?\.svg"), "group-", "aws-group"),
    (
        re.compile(r"Category-Icons_\d+/Arch-Category_64/Arch-Category_(.+?)()_64\.svg"),
        "cat-",
        "aws-category",
    ),
)
AWS_KINDS = {
    "aws": "the service",
    "aws-resource": "the resource",
    "aws-group": "the AWS group",
    "aws-category": "the AWS category",
}


def aws_name(stem: str, prefix: str) -> tuple:
    """The design's name and the words a person reads, from a file name of the package."""
    shade = ""
    for end in ("_Light", "_Dark"):
        if stem.endswith(end):
            shade = "-" + end[1:].lower()
            stem = stem[: -len(end)]
            break
    words = stem.replace("_", " ").replace("-", " ")
    short = re.sub(r"^(AWS|Amazon)[-_]", "", stem)
    slug = re.sub(r"[^a-z0-9]+", "-", short.lower()).strip("-")
    return f"aws-{prefix}{slug}{shade}", words + (f" ({shade[1:]})" if shade else "")


def aws_drawing(text: str) -> tuple:
    """The drawing of one AWS file, as AWS draws it, and the width and height of the file."""
    box = re.search(r'viewBox="0 0 ([\d.]+) ([\d.]+)"', text)
    if not box:
        raise ValueError("no viewBox")
    w, h = (round(float(v)) for v in box.groups())
    body = text[text.index(">", text.index("<svg")) + 1 : text.rindex("</svg>")]
    body = re.sub(r"<title>.*?</title>|<desc>.*?</desc>", "", body, flags=re.DOTALL)
    clip = re.search(r"<defs>\s*<clipPath[^>]*>\s*<rect ([^>]*)/>\s*</clipPath>\s*</defs>", body)
    if clip:
        rect = dict(re.findall(r'(\w[\w-]*)="([^"]*)"', clip[1]))
        whole = (
            rect.get("width") == str(w)
            and rect.get("height") == str(h)
            and "transform" not in rect
            and rect.get("x", "0") == "0"
            and rect.get("y", "0") == "0"
        )
        if not whole:
            raise ValueError("a clip smaller than the file")
        body = body.replace(clip[0], "")
        body = re.sub(r'\sclip-path="url\(#[\w-]+\)"', "", body)
    body = re.sub(r'\sid="[^"]*"', "", body)
    body = re.sub(r">\s+<", "><", body).strip()
    if re.search(
        r"url\(|href=|<use|<script|<image|<style|<defs|Gradient|<foreignObject|\son\w+\s*=",
        body,
        re.IGNORECASE,
    ):
        raise ValueError("expected a local vector drawing")
    ET.fromstring("<svg>" + body + "</svg>")
    return body, w, h


def aws_files(package: Path) -> tuple:
    """Each design of the package: its name, its file, and its index entry; and what was left out."""
    found, left = {}, []
    with zipfile.ZipFile(io.BytesIO(package.read_bytes())) as z:
        paths = sorted(p for p in z.namelist() if "__MACOSX" not in p and p.endswith(".svg"))
        # A service that AWS files under two categories has a file in each, in each colour.
        homes = {}
        for path in paths:
            homes.setdefault(path.rsplit("/", 1)[-1], set()).add(path.split("/")[1])
        for path in paths:
            for pattern, prefix, category in AWS_FAMILIES:
                m = pattern.fullmatch(path)
                if not m:
                    continue
                name, words = aws_name(m[1] + (m[2] or ""), prefix)
                if category == "aws" and len(homes[path.rsplit("/", 1)[-1]]) > 1:
                    home = path.split("/")[1].removeprefix("Arch_")
                    name += "-" + re.sub(r"[^a-z0-9]+", "-", home.lower()).strip("-")
                    words += f" ({home.replace('-', ' ')})"
                try:
                    body, w, h = aws_drawing(z.read(path).decode("utf-8"))
                except ValueError as why:
                    left.append(f"{path}: {why}")
                    break
                if name in found:
                    raise ValueError(f"two files of the package make '{name}'")
                colour = next(
                    (
                        c.lower()
                        for c in re.findall(r'fill="(#[0-9A-Fa-f]{6})"', body)
                        if c.upper() != "#FFFFFF"
                    ),
                    "#232f3e",
                )
                svg = (
                    f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
                    f'viewBox="0 0 {w} {h}">{body}</svg>\n'
                )
                found[name] = (
                    svg,
                    {
                        "category": category,
                        "accent": colour,
                        "purpose": f"Show {AWS_KINDS[category]} {words}",
                        "keywords": " ".join(
                            dict.fromkeys(f"{category.replace('-', ' ')} {words.lower()}".split())
                        ),
                        "flat": [w, h],
                        "source": "aws",
                    },
                )
                break
    if not found:
        raise ValueError("expected the AWS Architecture Icons package")
    return found, left


def import_aws(package: Path) -> int:
    """Replace the aws-* designs with the designs of the package, and keep every other one."""
    found, left = aws_files(package)
    index = json.loads((OUT / "index.json").read_text(encoding="utf-8"))
    clash = {n for n, v in index["assets"].items() if n in found and v.get("source") != "aws"}
    if clash:
        raise ValueError(f"the pack already has {', '.join(sorted(clash))}")
    with tempfile.TemporaryDirectory(dir=OUT.parent) as tmp:
        stage = Path(tmp) / "assets"
        shutil.copytree(OUT, stage)
        for name, entry in list(index["assets"].items()):
            if entry.get("source") == "aws":
                del index["assets"][name]
                (stage / "flat" / f"{name}.svg").unlink()
        for name, (svg, entry) in found.items():
            (stage / "flat" / f"{name}.svg").write_text(svg, encoding="utf-8")
            index["assets"][name] = entry
        (stage / "index.json").write_text(
            json.dumps(index, indent=1, sort_keys=True) + "\n", encoding="utf-8"
        )
        swap(stage, Path(tmp) / "previous")
    for line in left:
        print(f"left out {line}")
    print(f"imported {len(found)} AWS designs into {OUT}")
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
    if len(sys.argv) == 3 and sys.argv[1] == "--aws":
        sys.exit(import_aws(Path(sys.argv[2]).expanduser()))
    if len(sys.argv) != 2:
        sys.exit(__doc__.splitlines()[2].strip())
    sys.exit(main(Path(sys.argv[1]).expanduser()))
