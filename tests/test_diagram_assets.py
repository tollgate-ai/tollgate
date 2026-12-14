"""The guard of the asset rule: every shape, icon, arrow, and frame of every diagram is a
file of diagram/assets, placed by diagram/assets.py. The words, a patch of the page behind
words, and the page itself are the only things a diagram draws on its own."""

import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from diagram import assets, draw, look
from diagram.__main__ import catalog

ROOT = Path(__file__).resolve().parent.parent
SPECS = sorted((ROOT / "docs" / "diagrams" / "src").glob("*.json"))
NS = "{http://www.w3.org/2000/svg}"
DRAWN = {"path", "rect", "circle", "ellipse", "polygon", "polyline", "line", "image", "use"}
OWN = json.loads((ROOT / "setup" / "own_assets" / "index.json").read_text())


def spec_of(path: Path) -> dict:
    spec = json.loads(path.read_text())
    if "from" in spec:
        base = json.loads((path.parent / spec["from"]).read_text())
        spec = base | {k: v for k, v in spec.items() if k != "from"}
    return spec


def outside(svg: str):
    """Each drawn element that is not inside a group of a named asset."""
    found = []

    def walk(el, held):
        held = held or "data-asset" in el.attrib
        tag = el.tag.removeprefix(NS)
        if tag in DRAWN and not held:
            found.append(el)
        for kid in el:
            walk(kid, held)

    walk(ET.fromstring(svg), False)
    return found


class EveryDiagramIsAssets(unittest.TestCase):
    def test_every_shape_and_line_of_every_doc_diagram_is_an_asset(self):
        for path in SPECS:
            for theme in look.THEMES:
                with self.subTest(spec=path.name, theme=theme):
                    svg = draw(spec_of(path), theme)
                    page = look.THEMES[theme]["page"]
                    for el in outside(svg):
                        # Only a rect of the page colour: the page, or a patch behind words.
                        self.assertEqual(el.tag, f"{NS}rect", ET.tostring(el)[:120])
                        self.assertEqual(el.get("fill"), page, ET.tostring(el)[:120])
                        self.assertIsNone(el.get("stroke"), ET.tostring(el)[:120])

    def test_every_asset_a_diagram_names_is_a_real_file(self):
        known = set(assets.names())
        for path in SPECS:
            with self.subTest(spec=path.name):
                svg = draw(spec_of(path), "dark")
                named = set(re.findall(r'data-asset="([^"]+)"', svg))
                self.assertTrue(named, "a diagram with no asset")
                self.assertLessEqual(named, known)

    def test_no_gradient_marker_pattern_or_outside_file(self):
        for path in SPECS:
            for theme in look.THEMES:
                with self.subTest(spec=path.name, theme=theme):
                    svg = draw(spec_of(path), theme)
                    for bad in ("Gradient", "<marker", "<pattern", "url(#", "<image", "<script", "href="):  # fmt: skip
                        self.assertNotIn(bad, svg)

    def test_the_two_themes_differ_only_in_their_rules_and_words(self):
        """One copy of each file serves both themes: the light theme changes colours by rule."""
        own = {v for t in look.THEMES.values() for v in t.values()}
        for path in SPECS:
            with self.subTest(spec=path.name):
                spec = spec_of(path)
                clean = []
                for theme in look.THEMES:
                    svg = re.sub(r"<style>.*?</style>", "", draw(spec, theme), flags=re.DOTALL)
                    clean.append(
                        re.sub(
                            r'(fill|stroke)="(#[0-9a-f]{6})"',
                            lambda m: "" if m[2] in own else m[0],
                            svg,
                        )
                    )
                self.assertEqual(clean[0], clean[1])


class AConsumerProject(unittest.TestCase):
    def test_a_project_folder_builds_through_the_plugin(self):
        spec = {
            "title": "Sign in",
            "desc": "A person signs in; the server checks the password.",
            "nodes": [
                {
                    "id": "a",
                    "text": "Sign in",
                    "col": 0,
                    "row": 0,
                    "kind": "you",
                    "shape": "terminal",
                },
                {
                    "id": "b",
                    "text": "Check",
                    "col": 1,
                    "row": 0,
                    "kind": "server",
                    "shape": "decision",
                },
            ],
            "edges": [{"from": "a", "to": "b", "label": "password"}],
        }
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp, "docs", "diagrams")
            (folder / "src").mkdir(parents=True)
            (folder / "src" / "sign-in.json").write_text(json.dumps(spec))
            env = {**os.environ, "PYTHONPATH": str(ROOT)}
            run = subprocess.run(
                [sys.executable, "-P", "-m", "diagram", "build", "docs/diagrams"],
                cwd=tmp,
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(run.returncode, 0, run.stderr)
            for name in ("sign-in.svg", "sign-in-dark.svg"):
                svg = (folder / name).read_text()
                self.assertIn('data-asset="terminal"', svg)
                self.assertIn('data-asset="decision"', svg)
                self.assertTrue(svg.endswith("</svg>\n"))
            check = subprocess.run(
                [sys.executable, "-P", "-m", "diagram", "build", "docs/diagrams", "--check"],
                cwd=tmp,
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(check.returncode, 0, check.stdout + check.stderr)

    def test_a_bad_spec_ends_with_2_and_a_plain_message(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp, "src")
            src.mkdir()
            (src / "x.json").write_text(
                json.dumps(
                    {
                        "title": "x",
                        "desc": "x",
                        "nodes": [{"id": "a", "text": "A", "col": 0, "row": 0, "shape": "blob"}],
                    }
                )
            )
            run = subprocess.run(
                [sys.executable, "-P", "-m", "diagram", "build", tmp],
                env={**os.environ, "PYTHONPATH": str(ROOT)},
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(run.returncode, 2)
            self.assertIn("no asset 'blob'", run.stderr)
            self.assertIn("python3 -m diagram assets", run.stderr)
            self.assertNotIn("Traceback", run.stderr)


class TheAssetsCommand(unittest.TestCase):
    def test_it_lists_every_asset_with_what_a_spec_can_set(self):
        text = catalog()
        for name in assets.names():
            self.assertIn(f"  {name}: ", text)
        for word in (
            *assets.COLORS,
            *assets.ANIMATIONS,
            *assets.ENDS,
            *assets.frames(),
            *look.ROOM,
            *look.KINDS,
        ):
            self.assertIn(word, text)

    def test_one_category(self):
        text = catalog("uml")
        self.assertIn("  class: ", text)
        self.assertNotIn("  server: ", text)

    def test_an_unknown_category_ends_with_2(self):
        run = subprocess.run(
            [sys.executable, "-P", "-m", "diagram", "assets", "--category", "nope"],
            env={**os.environ, "PYTHONPATH": str(ROOT)},
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(run.returncode, 2)
        self.assertIn("Cannot list the assets: no category 'nope'", run.stderr)


class TheOptions(unittest.TestCase):
    def test_a_wrong_value_is_a_plain_error(self):
        with self.assertRaisesRegex(ValueError, "no animation 'wobble'"):
            assets.place("server", 0, 0, 64, animation="wobble")
        with self.assertRaisesRegex(ValueError, "no colour 'green'"):
            assets.color_of("green")
        with self.assertRaisesRegex(ValueError, "is not a frame"):
            assets.frame("server", 0, 0, 200, 200)
        with self.assertRaisesRegex(ValueError, "at least 80 by 80"):
            assets.frame("frame-box-wide", 0, 0, 60, 200)
        with self.assertRaisesRegex(ValueError, "no arrow end 'zigzag'"):
            assets.connector([(0, 0), (100, 0)], "#38bdf8", "zigzag")
        with self.assertRaisesRegex(ValueError, "the theme is one of"):
            assets.style("sepia")

    def test_each_animation(self):
        default = assets.place("process", 0, 0, 64)
        self.assertIn('class="flow"', default)
        self.assertIn('class="blink"', assets.place("server", 0, 0, 64))  # its own motion
        still = assets.place("process", 0, 0, 64, animation="none")
        self.assertNotIn('class="flow"', still)
        self.assertNotIn('pathLength="100"', still)
        for motion in ("blink", "lift", "spin"):
            moved = assets.place("server", 0, 0, 64, animation=motion)
            self.assertIn(f'<g class="{motion}">', moved)
            self.assertIn(f".{motion}{{", assets.style("dark"))

    def test_a_colour_paints_the_file_and_the_light_theme_maps_it(self):
        out = assets.place("server", 0, 0, 64, color=assets.COLORS["pink"])
        self.assertIn(assets.COLORS["pink"], out)
        self.assertNotIn(assets.accent("server"), out.replace(assets.COLORS["pink"], ""))
        light = assets.style("light")
        for dark in assets.COLORS.values():
            self.assertIn(f'[stroke="{dark}"]', light)

    def test_both_projections(self):
        flat = assets.place("server", 0, 0, 64)
        iso = assets.place("server", 0, 0, 64, projection="isometric")
        self.assertNotEqual(flat, iso)
        self.assertIn("isometric", assets.PROJECTIONS)

    def test_a_dashed_file_keeps_its_line_between_turns(self):
        """A file whose dashed line is its own motion, as dependency, keeps that line in view."""
        svg = assets.sequence(
            '<svg xmlns="http://www.w3.org/2000/svg">'
            + assets.place("dependency", 0, 0, 152)
            + assets.place("process", 0, 0, 64)
            + "</svg>"
        )
        dashed = re.search(r'<path d="M12 32H292"[^>]*>', svg)[0]
        self.assertIn('class="line"', dashed)
        self.assertEqual(svg.count('class="run"'), 1)


class TollgatesOwnFiles(unittest.TestCase):
    def test_they_are_in_the_index_and_do_not_shadow_the_pack(self):
        index = assets.index()["assets"]
        for name in OWN:
            self.assertEqual(index[name]["source"], "tollgate")
        pack = [n for n, v in index.items() if v.get("source") != "tollgate"]
        self.assertFalse(set(OWN) & set(pack))

    def test_they_follow_the_rules_of_the_pack(self):
        for name in OWN:
            with self.subTest(name=name):
                text = (ROOT / "setup" / "own_assets" / "flat" / f"{name}.svg").read_text()
                self.assertEqual(text, (assets.FOLDER / "flat" / f"{name}.svg").read_text())
                self.assertIn(
                    'stroke-width="3" stroke-linecap="round" stroke-linejoin="round"', text
                )
                self.assertRegex(
                    text, r'pathLength="100" stroke-dasharray="(10 90|18 82)" class="flow"'
                )
                colours = set(re.findall(r"#[0-9a-f]{6}", text))
                self.assertLessEqual(colours, {*assets.COLORS.values(), "#263655"})
                self.assertNotIn("Gradient", text)

    def test_the_new_ends_join_the_connector(self):
        for end in ("one", "zero-or-one", "one-or-many", "zero-or-many"):
            with self.subTest(end=end):
                out = assets.connector([(0, 0), (200, 0)], "#38bdf8", end, start=end)
                self.assertIn(f'data-asset="{end}"', out)


AWS = sorted(n for n, v in assets.index()["assets"].items() if v.get("source") == "aws")
AWS_CATEGORIES = {"aws", "aws-resource", "aws-group", "aws-category"}


class TheAwsIcons(unittest.TestCase):
    def test_every_file_is_in_the_index_and_every_entry_has_a_file(self):
        files = {p.stem for p in (assets.FOLDER / "flat").glob("aws-*.svg")}
        self.assertTrue(files)
        self.assertEqual(files, set(AWS))

    def test_each_entry_names_an_aws_category_and_matches_its_file(self):
        for name in AWS:
            with self.subTest(name=name):
                entry = assets.info(name)
                self.assertIn(entry["category"], AWS_CATEGORIES)
                self.assertNotIn("isometric", entry)
                root = ET.fromstring((assets.FOLDER / "flat" / f"{name}.svg").read_text())
                _x, _y, w, h = (float(v) for v in root.get("viewBox").split())
                self.assertEqual(entry["flat"], [w, h])

    def test_no_file_holds_a_script_a_link_a_style_or_a_gradient(self):
        banned = re.compile(
            r"url\(|href|<use|<script|<image|<style|<defs|Gradient|foreignObject|\son\w+=",
            re.IGNORECASE,
        )
        for name in AWS:
            with self.subTest(name=name):
                self.assertIsNone(banned.search(assets.drawing(name)))

    def test_no_theme_colour_so_nothing_repaints_them(self):
        theme = {*assets.COLORS.values(), "#263655"}
        for name in AWS:
            with self.subTest(name=name):
                colours = {c.lower() for c in re.findall(r"#[0-9a-fA-F]{6}", assets.drawing(name))}
                self.assertFalse(colours & theme)
                drawn = assets.place(name, 0, 0, 64, color=assets.COLORS["pink"])
                self.assertNotIn(assets.COLORS["pink"], drawn)

    def test_no_aws_name_shadows_another_design(self):
        others = {n for n, v in assets.index()["assets"].items() if v.get("source") != "aws"}
        self.assertFalse(others & set(AWS))
        self.assertFalse(set(OWN) & set(AWS))

    def test_one_never_lies_on_the_floor(self):
        with self.assertRaisesRegex(ValueError, "drawn flat only"):
            assets.floor("aws-transit-gateway", 0, 0, 64)

    def test_one_is_the_shape_of_a_flow_node(self):
        spec = {
            "title": "An AWS node",
            "desc": "One AWS service.",
            "nodes": [
                {
                    "id": "t",
                    "text": "Transit Gateway",
                    "col": 0,
                    "row": 0,
                    "shape": "aws-transit-gateway",
                }
            ],
            "edges": [],
        }
        for theme in ("light", "dark"):
            with self.subTest(theme=theme):
                svg = draw(spec, theme)
                self.assertIn('data-asset="aws-transit-gateway"', svg)
                self.assertIn("#8C4FFF", svg)

    def test_each_theme_gets_the_version_aws_drew_for_its_page(self):
        spec = {"nodes": [{"shape": "aws-res-internet-light"}, {"icon": "aws-group-cloud-dark"}]}
        light = assets.for_theme(spec, "light")["nodes"]
        dark = assets.for_theme(spec, "dark")["nodes"]
        self.assertEqual(
            [light[0]["shape"], light[1]["icon"]], ["aws-res-internet-light", "aws-group-cloud"]
        )
        self.assertEqual(
            [dark[0]["shape"], dark[1]["icon"]], ["aws-res-internet-dark", "aws-group-cloud-dark"]
        )
        self.assertEqual(assets.for_theme({"shape": "server"}, "dark"), {"shape": "server"})
        self.assertEqual(
            assets.for_theme({"shape": "aws-transit-gateway"}, "dark"),
            {"shape": "aws-transit-gateway"},
        )

    def test_the_sheet_leaves_them_out(self):
        sys.path.insert(0, str(ROOT / "docs" / "diagrams"))
        try:
            import build
        finally:
            sys.path.pop(0)
        self.assertNotIn("aws-", build.assets_sheet("light"))

    def test_the_catalog_lists_one_category(self):
        out = catalog("aws-group")
        self.assertIn("aws-group-region", out)
        self.assertNotIn("aws-transit-gateway", out)


class NoDesignName(unittest.TestCase):
    def test_the_design_name_is_only_in_the_connector_file_names(self):
        word = re.compile(r"pulse", re.IGNORECASE)
        allowed = re.compile(r"[a-z-]+-pulse")
        files = [
            *ROOT.glob("diagram/*.py"),
            *ROOT.glob("setup/*.py"),
            *ROOT.glob("skills/*/SKILL.md"),
            *ROOT.glob("docs/**/*.md"),
            ROOT / "README.md",
            ROOT / "CLAUDE.md",
            ROOT / "setup" / "own_assets" / "index.json",
        ]
        for path in files:
            if not path.is_file():
                continue
            with self.subTest(path=str(path.relative_to(ROOT))):
                text = allowed.sub("", path.read_text())
                if path.name == "import_assets.py":
                    text = text.replace("Pulse-Vectors", "")
                self.assertIsNone(word.search(text))


if __name__ == "__main__":
    unittest.main()
