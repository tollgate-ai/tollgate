"""A scene: assets on an isometric floor, numbered steps between them, a legend, and motion."""

import copy
import re
import unittest
import xml.etree.ElementTree as ET

from diagram import assets, draw, look, scene
from diagram.look import THEMES, text_width

NS = "{http://www.w3.org/2000/svg}"
SCENE = {
    "type": "scene",
    "title": "A sign-in",
    "desc": "Sam signs in at an app. The app asks the provider to check the password.",
    "caption": ["A sign-in", "Sam never gives the app a password"],
    "zones": [{"at": [250, -250, 750, 250], "kind": "server", "label": "The provider"}],
    "objects": [
        {
            "id": "sam",
            "asset": "person",
            "at": [0, 0],
            "kind": "you",
            "head": "Sam",
            "sub": "signs in",
        },
        {"id": "app", "asset": "browser", "at": [400, 0], "head": "The app"},
        {"id": "idp", "asset": "key", "at": [400, -400], "head": "The provider"},
    ],
    "steps": [
        {"from": "sam", "to": "app", "text": "Sam opens the app", "kind": "you"},
        {"from": "app", "to": "idp", "text": "The app asks the provider", "kind": "server"},
        {
            "from": "idp",
            "to": "app",
            "text": "The provider says yes",
            "kind": "check",
            "tone": "pass",
        },
    ],
}


def texts(svg):
    return [e.text or "" for e in ET.fromstring(svg).iter(f"{NS}text")]


def changed(**change):
    spec = copy.deepcopy(SCENE)
    spec.update(change)
    return spec


def lanes(svg):
    """The connector groups of the lanes, in the order of the steps."""
    return [g for g in ET.fromstring(svg).iter(f"{NS}g") if g.get("data-asset") in assets.ENDS]


def stroke(g):
    return next(e.get("stroke") for e in g.iter() if e.get("stroke"))


def luminance(hex_):
    def channel(v):
        v /= 255
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4

    r, g, b = (int(hex_[i : i + 2], 16) for i in (1, 3, 5))
    return 0.2126 * channel(r) + 0.7152 * channel(g) + 0.0722 * channel(b)


def contrast(a, b):
    hi, lo = sorted((luminance(a), luminance(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def on_page(theme, dark_value):
    """The colour an accent shows in a theme: the files hold the dark one."""
    return dark_value if theme == "dark" else assets.index()["colors"]["light"][dark_value]


class SceneTest(unittest.TestCase):
    def test_it_draws_in_light_and_dark_with_every_word(self):
        for theme in THEMES:
            with self.subTest(theme=theme):
                svg = draw(SCENE, theme)
                ET.fromstring(svg)
                said = " | ".join(texts(svg))
                for word in ("Sam", "The app", "The provider", "Sam opens the app", "SIGN-IN"):
                    self.assertIn(word, said.upper() if word.isupper() else said)

    def test_the_page_follows_the_theme_and_the_surface_is_solid(self):
        light, dark = draw(SCENE, "light"), draw(SCENE, "dark")
        self.assertIn(THEMES["light"]["page"], light)
        self.assertIn(THEMES["dark"]["page"], dark)
        self.assertIn(".surface{fill:#263655}", dark, "the dark surface is the navy of the assets")
        self.assertIn(".surface{fill:#ffffff}", light, "the light surface is white")
        for svg in (light, dark):
            self.assertNotIn("Gradient", svg, "no gradient anywhere")
            self.assertNotIn("url(#", svg)
        self.assertNotIn('[stroke="#263655"]', dark, "the files are stored in the dark theme")
        self.assertIn('[stroke="#263655"]{stroke:#bdcee6}', light, "the relief is repainted")
        self.assertIn('[stroke="#a78bfa"]{stroke:#6941bb}', light, "an accent gets a deeper hue")
        self.assertNotIn("{stroke:#6941bb}", dark, "the dark theme keeps the accents")

    def test_each_lane_takes_the_accent_of_its_kind_or_its_tone(self):
        for theme in THEMES:
            found = [stroke(g) for g in lanes(draw(SCENE, theme))]
            self.assertEqual(
                found,
                [
                    assets.color_of(look.KINDS["you"]),
                    assets.color_of(look.KINDS["server"]),
                    assets.color_of(look.TONES["pass"]),
                ],
                "the third step passes: its tone wins over its kind",
            )
        spec = changed()
        spec["steps"][0]["color"] = "orange"
        self.assertEqual(stroke(lanes(draw(spec, "light"))[0]), assets.COLORS["orange"])

    def test_the_lanes_stand_out_from_the_page_in_both_themes(self):
        """A lane is a line, not text: 3 to 1 against the page, in each theme."""
        for theme in THEMES:
            for name, dark_value in assets.COLORS.items():
                with self.subTest(theme=theme, color=name):
                    shown = on_page(theme, dark_value)
                    self.assertGreaterEqual(contrast(shown, THEMES[theme]["page"]), 3.0)

    def test_the_style_is_written_once(self):
        spec = changed()
        spec["objects"] += [
            {"id": "a", "asset": "person", "at": [0, 400], "head": "A"},
            {"id": "b", "asset": "person", "at": [0, 800], "head": "B"},
        ]
        svg = draw(spec, "light")
        self.assertEqual(svg.count("@keyframes blink"), 1)
        self.assertEqual(svg.count("@keyframes run"), 1)

    def test_two_copies_of_one_asset_do_not_share_ids(self):
        spec = changed()
        spec["objects"].append({"id": "b", "asset": "person", "at": [0, 400], "head": "B"})
        svg = draw(spec, "light")
        ids = re.findall(r'id="([^"]+)"', svg)
        self.assertEqual(len(ids), len(set(ids)))

    def test_an_object_is_its_file_on_the_floor(self):
        svg = draw(SCENE, "light")
        root = ET.fromstring(svg)
        (sam,) = root.findall(f".//{NS}g[@data-asset='person']")
        self.assertIn(
            "scale(", sam.get("transform"), "a design with an isometric file stands as it"
        )
        (key,) = root.findall(f".//{NS}g[@data-asset='key']")
        moved = [g.get("transform") or "" for g in key]
        self.assertEqual(
            sum(m.startswith("translate(0 ") for m in moved), assets.RELIEF, "its relief"
        )
        self.assertTrue(moved[-1].startswith("matrix("), "a flat design lies on the floor")
        (browser,) = root.findall(f".//{NS}g[@data-asset='browser']")
        self.assertTrue(browser is not None)

    def test_each_step_has_a_lane_and_a_number_on_it_and_in_the_legend(self):
        svg = draw(SCENE, "light")
        found = lanes(svg)
        self.assertEqual(len(found), 3)
        for g in found:
            self.assertEqual(g.get("data-asset"), "straight-pulse", "the default connector")
        said = texts(svg)
        for n in ("1", "2", "3"):
            self.assertGreaterEqual(said.count(n), 2, "a number on the lane and in the legend")
        spec = changed()
        spec["steps"][0]["end"] = "directed"
        self.assertEqual(lanes(draw(spec, "light"))[0].get("data-asset"), "directed")

    def test_the_lanes_run_and_the_objects_take_turns(self):
        svg = draw(SCENE, "light")
        for g in lanes(svg):
            self.assertIn(
                'class="line"', ET.tostring(g, encoding="unicode"), "a lane runs its dash"
            )
        root = ET.fromstring(svg)

        def turns(name):
            (g,) = root.findall(f".//{NS}g[@data-asset='{name}']")
            return set(
                re.findall(r"animation-delay:-([\d.]+)s", ET.tostring(g, encoding="unicode"))
            )

        zone, key = turns("frame-rounded-wide"), turns("key")
        self.assertEqual(len(zone), 1)
        self.assertEqual(len(key), 1)
        self.assertNotEqual(zone, key, "the zone and the flat key run their dash in turn")
        for name in ("person", "browser"):
            (g,) = root.findall(f".//{NS}g[@data-asset='{name}']")
            self.assertIn(
                'class="lift"', ET.tostring(g, encoding="unicode"), f"{name} keeps its own motion"
            )
        self.assertNotIn('class="flow"', svg)

    def test_motion_stops_for_readers_who_ask(self):
        svg = draw(SCENE, "light")
        self.assertIn(
            "@media(prefers-reduced-motion:reduce){.blink,.lift,.spin,.line{animation:none}}", svg
        )
        self.assertIn("@media(prefers-reduced-motion:reduce){.run{animation:none}}", svg)

    def test_an_object_moves_as_it_asks(self):
        spec = changed()
        spec["objects"][1]["animation"] = "lift"
        spec["objects"][2]["animation"] = "none"
        root = ET.fromstring(draw(spec, "light"))
        (app,) = root.findall(f".//{NS}g[@data-asset='browser']")
        self.assertIn('class="lift"', ET.tostring(app, encoding="unicode"))
        (idp,) = root.findall(f".//{NS}g[@data-asset='key']")
        self.assertNotIn('class="run"', ET.tostring(idp, encoding="unicode"), "none keeps it still")
        spec["objects"][0]["animation"] = "dance"
        with self.assertRaisesRegex(ValueError, "no animation 'dance'"):
            draw(spec, "light")

    def test_a_reply_runs_beside_its_request(self):
        svg = draw(SCENE, "light")
        paths = [g.find(f"{NS}path").get("d") for g in lanes(svg)]
        self.assertEqual(len(paths), 3)
        self.assertNotEqual(paths[1], paths[2])

    def test_a_long_caption_breaks_into_lines(self):
        spec = {**SCENE, "objects": [dict(o) for o in SCENE["objects"]]}
        spec["objects"][0]["sub"] = "a long caption that cannot stay on one single line"
        svg = draw(spec, "light")
        lines = [t for t in texts(svg) if t and t in spec["objects"][0]["sub"]]
        self.assertGreater(len(lines), 1)
        for line in lines:
            self.assertLessEqual(text_width(line, 12), scene.WRAP + 1)

    def test_a_zone_is_a_frame_file_laid_on_the_floor(self):
        svg = draw(SCENE, "light")
        (zone,) = ET.fromstring(svg).findall(f".//{NS}g[@data-asset='frame-rounded-wide']")
        outline = zone.find(f".//{NS}path").get("d")
        n = [float(v) for v in re.findall(r"-?\d+\.?\d*", outline)]
        (x0, y0), (x1, y1) = (n[0], n[1]), (n[2], n[3])
        self.assertNotEqual(y0, y1, "a side of the frame runs along the floor, not across the page")
        self.assertAlmostEqual(abs((y1 - y0) / (x1 - x0)), 0.5 / 0.866, places=2)
        self.assertIn('class="run"', ET.tostring(zone, encoding="unicode"), "it takes its turn")
        self.assertNotIn("<rect", ET.tostring(zone, encoding="unicode"))
        self.assertEqual(stroke(zone), assets.color_of(look.KINDS["server"]))
        spec = changed(zones=[dict(SCENE["zones"][0], frame="frame-dashed-wide")])
        self.assertIn('data-asset="frame-dashed-wide"', draw(spec, "light"))

    def test_a_zone_is_drawn_with_its_label(self):
        self.assertIn("THE PROVIDER", draw(SCENE, "light"))

    def test_the_legend_is_two_columns_when_it_is_long(self):
        spec = changed()
        spec["steps"] = [SCENE["steps"][i % 2] for i in range(8)]
        svg = draw(spec, "light")
        xs = {
            float(m)
            for m in re.findall(
                rf'<text x="([\d.]+)" y="[\d.]+" font-size="13" fill="{THEMES["light"]["text"]}"',
                svg,
            )
        }
        self.assertEqual(len(xs), 2)

    def test_the_page_holds_every_label(self):
        for theme in THEMES:
            root = ET.fromstring(draw(SCENE, theme))
            w = float(root.get("viewBox").split()[2])
            for t in root.iter(f"{NS}text"):
                x = float(t.get("x", 0))
                size = float(t.get("font-size", 12))
                span = text_width(t.text or "", size)
                anchor = t.get("text-anchor")
                left = x - span / 2 if anchor == "middle" else x
                self.assertGreaterEqual(left, -1, t.text)
                self.assertLessEqual(left + span, w + 1, t.text)

    def test_the_diagram_is_safe_and_accessible(self):
        text = draw(SCENE, "light")
        root = ET.fromstring(text)
        self.assertEqual(root.get("role"), "img")
        self.assertTrue(root.find(f"{NS}title").text and root.find(f"{NS}desc").text)
        for bad in ("script", "foreignObject", "image", "marker", "animateMotion"):
            self.assertFalse(root.findall(f".//{NS}{bad}"), bad)

    def test_mistakes_get_a_plain_message(self):
        cases = [
            (changed(title=""), "'title'"),
            (changed(desc=""), "'desc'"),
            (changed(objects=[]), "needs objects"),
            (changed(steps=[]), "needs steps"),
            (
                changed(steps=[{"from": "sam", "to": "nobody", "text": "x"}]),
                "'nobody' is not an object",
            ),
            (changed(steps=[{"from": "sam", "to": "app"}]), "needs 'text'"),
            (changed(steps=[{"from": "sam", "to": "app", "text": "x", "route": "up"}]), "route"),
            (changed(steps=[{"from": "sam", "to": "app", "text": "x", "tone": "meh"}]), "tone"),
            (
                changed(steps=[{"from": "sam", "to": "app", "text": "x", "end": "nope"}]),
                "end is one of",
            ),
            (changed(zones=[dict(SCENE["zones"][0], frame="key")]), "frame is one of"),
        ]
        for spec, message in cases:
            with self.subTest(message=message), self.assertRaises(ValueError) as err:
                draw(spec, "light")
            self.assertIn(message, str(err.exception))

    def test_an_unknown_asset_or_color_is_refused(self):
        spec = changed()
        spec["objects"][0]["asset"] = "dragon"
        with self.assertRaises(ValueError) as err:
            draw(spec, "light")
        self.assertIn("dragon", str(err.exception))
        spec = changed()
        spec["objects"][0]["color"] = "green"
        with self.assertRaises(ValueError):
            draw(spec, "light")

    def test_an_unknown_kind_is_refused(self):
        spec = changed()
        spec["steps"][0]["kind"] = "robot"
        with self.assertRaises(ValueError):
            draw(spec, "light")


class AssetsTest(unittest.TestCase):
    def test_two_projections_are_stored(self):
        folders = sorted(p.name for p in assets.FOLDER.iterdir() if p.is_dir())
        self.assertEqual(folders, ["flat", "isometric"])
        self.assertTrue(set(assets.names("isometric")) <= set(assets.names("flat")))
        self.assertIn("person", assets.names("isometric"))

    def test_a_file_is_placed_at_one_scale_with_its_lines_as_wide_as_in_the_file(self):
        art = assets.place("key", 10, 20, 64)
        self.assertIn('data-asset="key" transform="translate(10.0 20.0) scale(0.5000)"', art)
        self.assertIn('stroke-width="6"', art, "a line of 3 at half size stays 3 wide")
        self.assertIn('stroke-width="3"', assets.place("key", 0, 0, 64, line=0.5))

    def test_a_frame_is_redrawn_at_any_size_and_keeps_its_corners(self):
        art = assets.frame("frame-rounded-wide", 0, 0, 800, 400)
        self.assertIn(
            "M38.0 10.0L762.0 10.0Q790.0 10.0 790.0 38.0", art, "the corner keeps its radius"
        )
        self.assertIn('stroke-dasharray="6 94"', art)
        with self.assertRaisesRegex(ValueError, "not a frame"):
            assets.frame("key", 0, 0, 200, 200)
        with self.assertRaisesRegex(ValueError, "at least 80 by 80"):
            assets.frame("frame-rounded-wide", 0, 0, 60, 200)

    def test_the_shapes_run_their_line_in_turn_and_stop_on_request(self):
        m = assets.MARK
        svg = (
            f'<svg>{m}<path class="flow" pathLength="100"/><path class="flow" pathLength="100" style="color:red"/>'
            f'{m}<path class="flow" pathLength="100"/>{m}<path class="flow" pathLength="100"/></svg>'
        )
        out = assets.sequence(svg)
        delays = re.findall(r"animation-delay:-([\d.]+)s", out)
        self.assertEqual(len(delays), 4)
        self.assertEqual(delays[0], delays[1], "the lines of one shape run together")
        self.assertEqual(len(set(delays)), 3, "each shape has its own turn")
        self.assertIn('class="run"', out)
        self.assertIn("@keyframes run", out)
        self.assertIn("stroke-dashoffset:-100", out, "the line runs once round, as in the file")
        self.assertIn("@media(prefers-reduced-motion:reduce){.run{animation:none}}", out)
        self.assertNotIn('class="flow"', out)
        self.assertNotIn(m, out, "the marks are taken out")
        self.assertEqual(assets.sequence("<svg></svg>"), "<svg></svg>")
        still = assets.sequence(f"<svg>{assets.place('key', 0, 0, 64, animation='none')}</svg>")
        self.assertNotIn('class="run"', still, "a still file has no turn")
        self.assertNotIn("pathLength", still, "and no dash sits on its outline")

    def test_a_dashed_line_of_its_own_keeps_running_between_turns(self):
        out = assets.sequence(f"<svg>{assets.place('dependency', 0, 0, 152)}</svg>")
        self.assertIn('class="line"', out, "the line of the file is its dash: it runs all the time")
        self.assertNotIn('class="run"', out)

    def test_an_unknown_name_theme_or_animation_is_refused(self):
        with self.assertRaises(ValueError):
            assets.info("dragon")
        with self.assertRaises(ValueError):
            assets.style("pink")
        with self.assertRaises(ValueError):
            assets.place("key", 0, 0, 64, animation="dance")


if __name__ == "__main__":
    unittest.main()


class StepBadgeTest(unittest.TestCase):
    def test_badges_follow_lane_in_both_themes(self):
        for theme in THEMES:
            spec = changed()
            spec["steps"][0]["color"] = "orange"
            spec["steps"] *= 4
            root = ET.fromstring(draw(spec, theme))
            groups = root.findall(".//*[@data-step]")
            self.assertEqual(len(groups), len(spec["steps"]))
            for i, group in enumerate(groups, 1):
                self.assertEqual(group.get("tabindex"), "0")
                pair = group.findall(".//*[@data-asset='junction']")
                self.assertEqual([stroke(g) for g in pair], [scene.color(spec["steps"][i - 1])] * 2)
                self.assertEqual([n.text for n in group.findall(NS + "text")][:2], [str(i)] * 2)

    def test_viewer_escapes_title_and_links_both_files(self):
        import tempfile
        from pathlib import Path

        from diagram.viewer import viewer

        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder) / "a b.svg"
            file.write_text(draw(changed(title="<test>"), "light"))
            with self.assertRaises(ValueError):
                viewer(file)
            file.with_name("a b-dark.svg").write_text(draw(SCENE, "dark"))
            html = viewer(file)
            self.assertIn("&lt;test&gt;", html)
            self.assertIn('data="a%20b.svg"', html)
            self.assertIn('data="a%20b-dark.svg"', html)
            self.assertNotIn("<script", html)
