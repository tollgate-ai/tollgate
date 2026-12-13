"""The diagram package: flowchart shapes, scenes from a spec, the build command,
and the assets command."""

import json
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from diagram import assets, draw, flow, look, scene
from diagram.__main__ import build, catalog, main

NS = "{http://www.w3.org/2000/svg}"


def words(svg):
    return " ".join(e.text or "" for e in ET.fromstring(svg).iter())


class RegistryTest(unittest.TestCase):
    """One line in diagram.KINDS adds a kind: draw, the driver, and the guide follow."""

    def test_every_kind_draws_from_its_own_module(self):
        import diagram

        for kind in diagram.KINDS:
            with self.subTest(kind=kind):
                try:
                    svg = draw({"type": kind, "title": "t", "desc": "d"}, "light")
                except ValueError as err:
                    self.assertNotIn("no diagram type", str(err))
                else:
                    self.assertTrue(svg.startswith("<svg"))

    def test_an_unknown_type_names_every_kind(self):
        import diagram

        with self.assertRaises(ValueError) as err:
            draw({"type": "pie"}, "light")
        for kind in diagram.KINDS:
            self.assertIn(kind, str(err.exception))

    def test_the_driver_knows_every_kind_and_the_guide_has_its_format(self):
        import diagram
        from driver.driver import DIAGRAM_TYPES, diagram_guide

        self.assertEqual(DIAGRAM_TYPES, tuple(diagram.KINDS))
        guide = diagram_guide("a diagram")
        for kind, (_, label) in diagram.KINDS.items():
            with self.subTest(kind=kind):
                head = f"## The format of {label}\n\n"
                self.assertIn(head, guide)
                self.assertTrue(guide.split(head, 1)[1].strip())


class ShapesTest(unittest.TestCase):
    def test_every_shape_draws_its_file_with_its_text_inside(self):
        nodes = [
            {"id": s, "text": f"{s} title\nline", "col": i % 4, "row": i // 4, "shape": s}
            for i, s in enumerate(look.ROOM)
        ]
        svg = draw(
            {"title": "Shapes", "desc": "Every shape.", "nodes": nodes, "edges": []}, "light"
        )
        root = ET.fromstring(svg)
        drawn = [g.get("data-asset") for g in root.iter(f"{NS}g") if g.get("data-asset")]
        for s in look.ROOM:
            with self.subTest(shape=s):
                self.assertIn(f"{s} title", words(svg))
                self.assertIn(s, drawn, "the shape is the file of that name")
        for tag in ("polygon", "ellipse", "circle", "line", "marker", "linearGradient"):
            self.assertEqual(root.findall(f".//{NS}{tag}"), [], f"no {tag} drawn by hand")

    def test_a_diamond_keeps_its_height_and_a_pill_its_own(self):
        spec = {
            "title": "t",
            "desc": "d",
            "edges": [],
            "nodes": [
                {"id": "a", "text": "Start\nhere", "col": 0, "row": 0, "shape": "terminal"},
                {
                    "id": "q",
                    "text": "Pass?\nthe tests\non the server",
                    "col": 1,
                    "row": 0,
                    "shape": "decision",
                },
            ],
        }
        boxes = flow.layout(spec)
        pill = boxes["a"]["b"] - boxes["a"]["t"]
        diamond = boxes["q"]["b"] - boxes["q"]["t"]
        self.assertGreater(diamond, pill)
        self.assertAlmostEqual(boxes["a"]["y"], boxes["q"]["y"], delta=1)

    def test_a_shape_that_is_not_an_asset_is_a_plain_error(self):
        spec = {
            "title": "t",
            "desc": "d",
            "edges": [],
            "nodes": [{"id": "a", "text": "A", "col": 0, "row": 0, "shape": "blob"}],
        }
        with self.assertRaises(ValueError) as err:
            draw(spec, "light")
        self.assertIn("blob", str(err.exception))


class BuildTest(unittest.TestCase):
    def test_build_draws_both_themes_and_check_sees_drift(self):
        with tempfile.TemporaryDirectory() as d:
            src = Path(d, "src")
            src.mkdir()
            spec = {
                "title": "One step",
                "desc": "d",
                "nodes": [{"id": "a", "text": "A step", "col": 0, "row": 0}],
                "edges": [],
            }
            (src / "one.json").write_text(json.dumps(spec))
            self.assertEqual(sorted(build(d)), ["one-dark.svg", "one.svg"])
            self.assertEqual(build(d, check=True), [])
            spec["nodes"][0]["text"] = "Another step"
            (src / "one.json").write_text(json.dumps(spec))
            self.assertEqual(len(build(d, check=True)), 2)

    def test_a_spec_drawn_from_another_spec_follows_its_changes(self):
        with tempfile.TemporaryDirectory() as d:
            src = Path(d, "src")
            src.mkdir()
            base = {
                "type": "c4",
                "level": "context",
                "title": "A shop",
                "desc": "d",
                "elements": [
                    {"id": "a", "type": "person", "name": "Buyer", "col": 0, "row": 0},
                    {"id": "s", "type": "system", "name": "Shop", "col": 1, "row": 0},
                ],
                "relations": [{"from": "a", "to": "s", "label": "Buys"}],
            }
            (src / "shop.json").write_text(json.dumps(base))
            (src / "shop-isometric.json").write_text(
                json.dumps({"from": "shop.json", "style": "isometric"})
            )
            build(d)
            drawn = Path(d, "shop-isometric.svg").read_text()
            as_scene = draw(scene.from_c4(base | {"style": "isometric"}), "light")
            self.assertEqual(drawn, as_scene.rstrip("\n") + "\n", "drawn as a scene")
            self.assertIn("Buyer", drawn)
            base["elements"][0]["name"] = "Seller"
            (src / "shop.json").write_text(json.dumps(base))
            self.assertIn("shop-isometric.svg", build(d, check=True))

    def test_a_spec_from_a_missing_spec_says_so(self):
        with tempfile.TemporaryDirectory() as d:
            src = Path(d, "src")
            src.mkdir()
            (src / "x.json").write_text(json.dumps({"from": "gone.json"}))
            with self.assertRaises(ValueError) as err:
                build(d)
            self.assertIn("gone.json", str(err.exception))


class AssetsCommandTest(unittest.TestCase):
    """python3 -m diagram assets lists what a spec can name."""

    def test_the_list_names_every_asset_and_every_option(self):
        text = catalog()
        for name in assets.names():
            self.assertIn(f"  {name}: ", text)
        for option in (*assets.COLORS, *assets.ANIMATIONS, *assets.ENDS, *assets.frames()):
            self.assertIn(option, text)
        for kind in look.KINDS:
            self.assertIn(kind, text)

    def test_one_category_lists_only_its_assets(self):
        text = catalog("uml")
        self.assertIn("  class: ", text)
        self.assertNotIn("  server: ", text)

    def test_an_unknown_category_is_a_plain_error_and_exit_2(self):
        import contextlib
        import io

        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            self.assertEqual(main(["assets", "--category", "nope"]), 2)
        self.assertIn("Cannot list the assets: no category 'nope'", err.getvalue())


if __name__ == "__main__":
    unittest.main()


STILL_FLOW = {
    "title": "Two steps",
    "desc": "One step, then another.",
    "nodes": [
        {"id": "a", "text": "A", "col": 0, "row": 0, "kind": "you"},
        {"id": "b", "text": "B", "col": 1, "row": 0, "kind": "server"},
    ],
    "edges": [{"from": "a", "to": "b"}],
}


class EveryDiagramMovesTest(unittest.TestCase):
    """Every diagram moves through its assets, so build has no warning about motion."""

    def test_build_is_quiet_and_the_drawing_moves(self):
        import contextlib
        import io

        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "src").mkdir()
            (Path(tmp) / "src" / "one.json").write_text(json.dumps(STILL_FLOW))
            err = io.StringIO()
            with contextlib.redirect_stderr(err):
                build(tmp)
            self.assertEqual(err.getvalue(), "")
            svg = (Path(tmp) / "one.svg").read_text()
        self.assertIn('class="run"', svg, "the shapes run in turn")
        self.assertIn('class="line"', svg, "the arrow runs its dash")
