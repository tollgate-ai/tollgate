"""Every diagram moves through its assets: the arrows run their dash all the time, and the
shapes run the dash of their file one after another. "animation" sets a node's motion."""

import json
import re
import unittest
from pathlib import Path

from diagram import assets, draw

SRC = Path(__file__).resolve().parent.parent / "docs" / "diagrams" / "src"
# One docs diagram of each kind.
KINDS = {
    "flow": "one-ticket",
    "c4": "c4-context",
    "sequence": "one-ticket-sequence",
    "state": "task-lifecycle",
    "usecase": "usecase",
    "class": "plan-model",
    "er": "store-records",
    "scene": "how-it-works",
}


def spec(name: str, **extra) -> dict:
    return {**json.loads((SRC / f"{name}.json").read_text()), **extra}


def runs(svg: str) -> list:
    """The delay of each dash that runs in its turn."""
    return re.findall(r'class="run" style="animation-delay:(-?[0-9.]+)s"', svg)


def style(svg: str) -> str:
    return "".join(re.findall(r"<style>(.*?)</style>", svg, re.DOTALL))


TWO = {
    "title": "Two steps",
    "desc": "One step, then another.",
    "nodes": [
        {"id": "a", "text": "A", "col": 0, "row": 0},
        {"id": "b", "text": "B", "col": 1, "row": 0},
    ],
    "edges": [{"from": "a", "to": "b"}],
}


class MotionTest(unittest.TestCase):
    def test_every_kind_runs_its_arrows_and_its_shapes_in_light_and_dark(self):
        for kind, name in KINDS.items():
            with self.subTest(kind=kind):
                light, dark = draw(spec(name), "light"), draw(spec(name), "dark")
                self.assertIn('class="line"', light, "an arrow runs its dash")
                self.assertGreater(len(runs(light)), 1, "the shapes run in turn")
                self.assertEqual(runs(light), runs(dark))
                self.assertEqual(light.count('class="line"'), dark.count('class="line"'))
                self.assertNotIn('class="flow"', light, "every dash of a file is given its turn")

    def test_the_shapes_take_turns_and_do_not_move_in_step(self):
        delays = runs(draw(spec("one-ticket"), "light"))
        self.assertGreater(len(set(delays)), 1)
        rules = style(draw(spec("one-ticket"), "light"))
        self.assertIn("@keyframes run", rules)
        self.assertRegex(rules, r"\.line\{animation:line [0-9.]+s linear infinite\}")

    def test_a_reader_who_asks_for_less_motion_sees_nothing_move(self):
        for kind, name in KINDS.items():
            with self.subTest(kind=kind):
                rules = style(draw(spec(name), "light"))
                self.assertIn("@media(prefers-reduced-motion:reduce){.run{animation:none}}", rules)
                self.assertRegex(
                    rules, r"prefers-reduced-motion:reduce\)\{[^}]*\.line\{animation:none\}"
                )

    def test_animation_none_keeps_a_node_still_and_the_others_run(self):
        moving = draw(TWO, "light")
        still = draw(
            {**TWO, "nodes": [{**TWO["nodes"][0], "animation": "none"}, TWO["nodes"][1]]}, "light"
        )
        self.assertEqual(len(runs(still)), len(runs(moving)) - 1)
        first = re.search(r'<g data-asset="process"[^>]*>(.*?)</g></g>', still, re.DOTALL)[1]
        self.assertNotIn('class="run"', first)
        self.assertNotIn('pathLength="100"', first, "the dash is gone, the outline stays")

    def test_blink_lift_and_spin_move_the_whole_design(self):
        for motion in ("blink", "lift", "spin"):
            with self.subTest(motion=motion):
                node = {**TWO["nodes"][0], "animation": motion}
                svg = draw({**TWO, "nodes": [node, TWO["nodes"][1]]}, "light")
                self.assertIn(f'<g class="{motion}">', svg)
                self.assertIn(f"@keyframes {motion}", style(svg))

    def test_an_unknown_animation_is_a_plain_error(self):
        node = {**TWO["nodes"][0], "animation": "wobble"}
        with self.assertRaises(ValueError) as err:
            draw({**TWO, "nodes": [node, TWO["nodes"][1]]}, "light")
        self.assertIn("wobble", str(err.exception))
        for name in assets.ANIMATIONS:
            self.assertIn(name, str(err.exception))

    def test_a_dashed_line_file_keeps_its_line_between_turns(self):
        # In "dependency" and "frame-dashed-wide" the dashed line is the file's own dash:
        # it runs all the time, so the line never hides.
        edges = [{"from": "a", "to": "b", "end": "dependency"}]
        svg = draw(
            {
                **TWO,
                "edges": edges,
                "groups": [{"label": "g", "nodes": ["a"], "frame": "frame-dashed-wide"}],
            },
            "light",
        )
        for name in ("dependency", "frame-dashed-wide"):
            with self.subTest(file=name):
                group = re.search(f'<g data-asset="{name}"[^>]*>(.*?)</g>', svg, re.DOTALL)[1]
                self.assertIn('class="line"', group)
                self.assertNotIn('class="run"', group)

    def test_a_c4_diagram_moves_in_the_isometric_drawing_too(self):
        iso = draw(spec("c4-container", style="isometric"), "light")
        self.assertIn('class="line"', iso, "each lane runs its dash")
        # An isometric file has no dash of its own: it moves by its own blink and lift.
        self.assertRegex(iso, r'class="(blink|lift)"')


if __name__ == "__main__":
    unittest.main()
