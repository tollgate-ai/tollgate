"""Every diagram is an accessible SVG file, light and dark, drawn from its spec."""

import re
import subprocess
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from diagram import assets
from diagram.look import THEMES

ROOT = Path(__file__).resolve().parent.parent
DIAGRAMS = ROOT / "docs" / "diagrams"
NS = "{http://www.w3.org/2000/svg}"
SKIP = {".git", "node_modules", "dist", ".tollgate", "fixtures", "assets", "own_assets"}


def files(pattern):
    return [p for p in ROOT.rglob(pattern) if not SKIP & set(p.relative_to(ROOT).parts)]


def luminance(color):
    rgb = [int(color[i : i + 2], 16) / 255 for i in (1, 3, 5)]
    rgb = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
    return 0.2126 * rgb[0] + 0.7152 * rgb[1] + 0.0722 * rgb[2]


def contrast(a, b):
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


class TestDiagrams(unittest.TestCase):
    def test_each_object_in_a_scene_names_itself(self):
        # A scene is read through its words: each object has a head, and each step says its text.
        import json

        from diagram import assets

        for src in sorted((DIAGRAMS / "src").glob("*.json")):
            spec = json.loads(src.read_text())
            if spec.get("type") != "scene":
                continue
            for o in spec["objects"]:
                with self.subTest(file=src.name, object=o["id"]):
                    self.assertTrue(o.get("head"), "give the object a 'head'")
                    self.assertIn(o["asset"], assets.names())

    def test_no_mermaid_in_markdown(self):
        found = [
            str(p.relative_to(ROOT))
            for p in files("*.md")
            if "```mermaid" in p.read_text(errors="ignore")
        ]
        self.assertEqual(found, [], "draw these as SVG with the diagram skill")

    def test_every_svg_is_accessible_and_safe(self):
        svgs = files("*.svg")
        self.assertTrue(svgs)
        for path in svgs:
            with self.subTest(path=str(path.relative_to(ROOT))):
                text = path.read_text()
                root = ET.fromstring(text)
                self.assertEqual(root.get("role"), "img")
                self.assertTrue(root.get("viewBox"))
                ids = (root.get("aria-labelledby") or "").split()
                self.assertEqual(len(ids), 2, "aria-labelledby names a title and a desc")
                title = root.find(f"{NS}title")
                desc = root.find(f"{NS}desc")
                self.assertIsNotNone(title)
                self.assertIsNotNone(desc)
                self.assertEqual([title.get("id"), desc.get("id")], ids)
                self.assertTrue((title.text or "").strip() and (desc.text or "").strip())
                self.assertTrue(root.findall(f".//{NS}text"), "use real text")
                for bad in ("script", "foreignObject", "image"):
                    self.assertFalse(root.findall(f".//{NS}{bad}"), bad)
                self.assertIsNone(re.search(r"\son[a-z]+\s*=", text), "event attribute")
                self.assertNotIn("prefers-color-scheme", text)
                self.assertIsNone(re.search(r"(href|src)=\"(https?:|//)", text), "external file")
                self.assertNotIn("@import", text)
                self.assertIsNone(re.search(r"url\(\s*['\"]?(https?:|//)", text), "external file")
                if "@keyframes" in text or "<animate" in text:
                    self.assertIn("prefers-reduced-motion", text, "motion must stop on request")

    def test_words_are_for_people(self):
        """No internal names in a picture: tag names, long hex ids, file paths."""
        for path in files("*.svg"):
            words = " ".join(
                e.text or ""
                for e in ET.fromstring(path.read_text()).iter()
                if e.tag in (f"{NS}text",)
            )
            with self.subTest(path=path.name):
                self.assertNotRegex(words, r"tg/|\b[0-9a-f]{12,}\b|\.py\b|\.ya?ml\b")

    def test_no_diagram_is_all_gray(self):
        """Gray is for what is outside the story. A diagram needs color that means something."""
        import json

        for spec in (DIAGRAMS / "src").glob("*.json"):
            data = json.loads(spec.read_text())
            if data.get("type") == "scene" or "nodes" not in data:
                continue  # a scene, or the callouts of a view drawn by build.py
            kinds = {n.get("kind", "neutral") for n in data["nodes"]}
            with self.subTest(diagram=spec.stem):
                self.assertNotEqual(kinds, {"neutral"}, "give the boxes the kind that drives them")

    def test_light_and_dark_twins(self):
        for path in DIAGRAMS.glob("*.svg"):
            twin = (
                path.with_name(path.stem[:-5] + ".svg")
                if path.stem.endswith("-dark")
                else path.with_name(path.stem + "-dark.svg")
            )
            self.assertTrue(twin.exists(), f"{path.name} has no twin {twin.name}")

    def test_generator_output_is_current(self):
        result = subprocess.run(
            [sys.executable, str(DIAGRAMS / "build.py"), "--check"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stdout)

    def test_theme_colors_meet_contrast(self):
        colors = assets.index()["colors"]
        for name, t in THEMES.items():
            # Words sit on the page, or on the solid surface of a shape.
            for ground in (t["page"], colors["surface"][name]):
                with self.subTest(theme=name, ground=ground):
                    self.assertGreaterEqual(contrast(t["text"], ground), 4.5)
                    self.assertGreaterEqual(contrast(t["sub"], ground), 4.5)
            # An accent is a line: 3 to 1 against the page, as for any shape that is not text.
            for accent in assets.COLORS.values():
                value = accent if name == "dark" else colors["light"][accent]
                with self.subTest(theme=name, accent=value):
                    self.assertGreaterEqual(contrast(value, t["page"]), 3.0)

    def test_no_words_in_an_accent(self):
        light = assets.index()["colors"]["light"]
        accents = {*assets.COLORS.values(), *(light[a] for a in assets.COLORS.values())}
        for path in DIAGRAMS.glob("*.svg"):
            root = ET.fromstring(path.read_text())
            with self.subTest(path=path.name):
                for e in root.iter(f"{NS}text"):
                    self.assertNotIn(e.get("fill"), accents, e.text)

    def test_every_shape_and_arrow_is_an_asset(self):
        """Only the files of diagram/assets draw: the rest of a drawing is words, the patch
        under them, and the page."""
        known = set(assets.names())
        for path in DIAGRAMS.glob("*.svg"):
            root = ET.fromstring(path.read_text())
            with self.subTest(path=path.name):
                for bad in ("linearGradient", "radialGradient", "marker", "pattern"):
                    self.assertEqual(root.findall(f".//{NS}{bad}"), [], bad)
                for g in root.iter(f"{NS}g"):
                    if g.get("data-asset"):
                        self.assertIn(g.get("data-asset"), known)
                inside = {
                    id(e) for g in root.iter(f"{NS}g") if g.get("data-asset") for e in g.iter()
                }
                for e in root.iter():
                    tag = e.tag.removeprefix(NS)
                    if tag in ("path", "circle", "ellipse", "polygon", "polyline", "line"):
                        self.assertIn(id(e), inside, f"a {tag} outside an asset")
                    if tag == "rect" and id(e) not in inside:
                        # The page, or the patch of page under a label.
                        self.assertIn(e.get("fill"), {t["page"] for t in THEMES.values()})

    def test_every_diagram_is_used(self):
        markdown = "".join(p.read_text(errors="ignore") for p in files("*.md"))
        for spec in (DIAGRAMS / "src").glob("*.json"):
            with self.subTest(diagram=spec.stem):
                self.assertIn(f"{spec.stem}.svg", markdown)
                self.assertIn(f"{spec.stem}-dark.svg", markdown)


if __name__ == "__main__":
    unittest.main()
