import unittest
from xml.etree import ElementTree as ET

from diagram import assets, draw
from diagram.export import standalone


class JourneyTest(unittest.TestCase):
    def setUp(self):
        self.spec = {
            "type": "journey",
            "title": "Edit & review",
            "desc": "Send changes back",
            "stages": [
                {"asset": "worktree", "head": "Edit <code>"},
                {"asset": "review-code", "head": "Review", "projection": "flat"},
            ],
        }

    def test_feedback_and_themes(self):
        for theme in ("light", "dark"):
            plain = draw(self.spec, theme)
            retry = {"from": 2, "to": 1, "label": "Try & check"}
            svg = draw(dict(self.spec, retry=retry), theme)
            self.assertIn("Edit &lt;code&gt;", svg)
            self.assertIn("Try &amp; check", svg)
            self.assertGreater(
                int(ET.fromstring(svg).get("height")), int(ET.fromstring(plain).get("height"))
            )
            self.assertIn(assets.SURFACES[theme]["purple"], svg)

    def test_invalid_routes(self):
        for a, b in [(1, 2), (2, 0), (3, 2), (2, 2), (2, True)]:
            with self.assertRaises(ValueError):
                draw(dict(self.spec, retry={"from": a, "to": b, "label": "Fix"}), "light")

    def test_unavailable_views(self):
        for view in ("other", None, []):
            with self.assertRaises(ValueError):
                draw(dict(self.spec, projection=view), "dark")

    def test_exports(self):
        for view in ("flat", "isometric"):
            for name in assets.names(view):
                svg = standalone(name, view)
                ET.fromstring(svg)
                self.assertNotIn("<script", svg)
                self.assertNotIn("<image", svg)
                self.assertIn("prefers-color-scheme", svg)
                self.assertIn("prefers-reduced-motion", svg)

    def test_original_sources_survive_export(self):
        from diagram.export import originals

        for view, drawings in originals().items():
            for name, svg in drawings.items():
                self.assertEqual(standalone(name, view), svg)
                self.assertIn(name, assets.names(view))

    def test_tollgate_objects_have_depth_and_motion(self):
        for name, item in assets.index()["assets"].items():
            if item["category"] != "tollgate":
                continue
            with self.subTest(name=name):
                self.assertEqual(assets.size(name, "isometric"), (256, 256))
                svg = standalone(name, "isometric")
                self.assertIn("linearGradient", svg)
                self.assertRegex(svg, r'class="(blink|lift|run)"')

    def test_driver_play_and_arrows_share_the_base_center(self):
        import re

        root = ET.fromstring(standalone("driver-loop", "isometric"))
        base = root.find(".//{*}ellipse")
        self.assertIsNone(root.find(".//{*}g[@class='lift']"))
        _, arrows, motion, play = root.findall(".//{*}path")
        self.assertEqual(arrows.get("d"), motion.get("d"))
        points = [
            tuple(map(float, pair)) for pair in re.findall(r"M([\d.]+) ([\d.]+)", arrows.get("d"))
        ]
        cx, cy = [(a + b) / 2 for a, b in zip(points[0], points[2])]
        self.assertEqual((cx, cy), (float(base.get("cx")), float(base.get("cy"))))
        vertices = re.findall(r"[ML]([\d.]+) ([\d.]+)", play.get("d"))
        self.assertEqual(len(vertices), 3)
        self.assertEqual([sum(map(float, axis)) / 3 for axis in zip(*vertices)], [cx, cy])

    def test_folded_connectors_and_wrapped_text(self):
        from unittest.mock import patch

        from diagram import look

        for theme in ("light", "dark"):
            for count in (4, 5, 6):
                stage = {
                    "asset": "hook",
                    "head": "Check the tool call before running it",
                    "sub": "Make sure the changes follow project rules.",
                }
                spec = dict(self.spec, stages=[stage] * count, layout="snake")
                with patch.object(assets, "connector", wraps=assets.connector) as arrow:
                    root = ET.fromstring(draw(spec, theme))
                cols = (count + 1) // 2
                routes = [call.args[0] for call in arrow.call_args_list]
                self.assertEqual(len(routes), count - 1)
                for i, ((x, y), (u, v)) in enumerate(routes, 1):
                    expected = (64, 0) if i < cols else (0, 64) if i == cols else (-64, 0)
                    self.assertEqual((u - x, v - y), expected)
                for text in root.findall(".//{*}text"):
                    self.assertLess(look.text_width(text.text, int(text.get("font-size"))), 208)
                    self.assertLess(float(text.get("y")), float(root.get("height")) - 24)

    def test_auto_retry_uses_one_row(self):
        spec = dict(self.spec, stages=self.spec["stages"] * 3)
        self.assertEqual(draw(spec, "dark"), draw(dict(spec, layout="snake"), "dark"))
        spec["retry"] = {"from": 5, "to": 2, "label": "Revise"}
        self.assertEqual(draw(spec, "light"), draw(dict(spec, layout="row"), "light"))
        with self.assertRaises(ValueError):
            draw(dict(spec, layout="snake"), "light")
