"""The state machine kind: states, the initial dot and the final ring, labeled
transitions, self-transitions, and one level of nested states, drawn from the files of
diagram/assets."""

import copy
import json
import re
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from diagram import assets, draw
from diagram.look import text_width
from diagram.state import PSEUDO

EXAMPLE = (
    Path(__file__).resolve().parent.parent / "docs" / "diagrams" / "src" / "task-lifecycle.json"
)

NS = "{http://www.w3.org/2000/svg}"
FILES = ("state", "initial-state", "final-state", "frame-rounded-wide")


def words(svg):
    return " ".join(e.text or "" for e in ET.fromstring(svg).iter(f"{NS}text"))


def numbers(d):
    return [float(v) for v in re.findall(r"-?\d+(?:\.\d+)?", d)]


def groups(svg, *names):
    return [g for g in ET.fromstring(svg).iter(f"{NS}g") if g.get("data-asset") in names]


def placed(g):
    """(left, top, scale) of a file placed at one scale."""
    x, y, s = numbers(g.get("transform"))
    return x, y, s


def boxes(svg, found):
    """The box of each state as (left, top, right, bottom), by the order of the drawing:
    the states with children first, then the others, each in the order of the spec."""
    parents = {s["parent"] for s in found["states"] if s.get("parent")}
    order = [s for s in found["states"] if s["id"] in parents]
    order += [s for s in found["states"] if s["id"] not in parents]
    drawn = groups(svg, *FILES)
    out = {}
    for s, g in zip(order, drawn, strict=True):
        name = g.get("data-asset")
        if name == "frame-rounded-wide":
            pts = numbers(" ".join(p.get("d") for p in g.iter(f"{NS}path")))
            xs, ys = pts[0::2], pts[1::2]
            out[s["id"]] = (min(xs), min(ys), max(xs), max(ys))
        else:
            x, y, k = placed(g)
            w, h = assets.size(name)
            if name == "state":
                out[s["id"]] = (x, y, x + w * k, y + h * k)
            else:  # the drawing of a pseudo state fills a square of PSEUDO in the file's middle
                cx, cy = x + w * k / 2, y + h * k / 2
                out[s["id"]] = (cx - PSEUDO / 2, cy - PSEUDO / 2, cx + PSEUDO / 2, cy + PSEUDO / 2)
        kind = {"state": "text", "initial-state": "initial", "final-state": "final"}
        assert name == "frame-rounded-wide" or s.get(kind[name]), (s["id"], name)
    return out


def arrows(svg):
    """The line of each transition: the first path of its connector."""
    return [numbers(g.find(f"{NS}path").get("d")) for g in groups(svg, "straight-pulse")]


SPEC = {
    "type": "state",
    "title": "A door",
    "desc": "A door opens and shuts, and locks.",
    "names": {"server": "The house"},
    "states": [
        {"id": "start", "initial": True, "col": 0, "row": 0},
        {"id": "shut", "text": "Shut\nNobody walks through", "col": 1, "row": 0, "kind": "you"},
        {
            "id": "open",
            "text": "Open\nPeople walk through",
            "col": 2,
            "row": 0,
            "kind": "ai",
            "icon": "home",
        },
        {
            "id": "locked",
            "text": "Locked\nOnly a key opens it",
            "col": 1,
            "row": 1,
            "kind": "server",
        },
        {"id": "gone", "final": True, "col": 3, "row": 0},
    ],
    "transitions": [
        {"from": "start", "to": "shut"},
        {"from": "shut", "to": "open", "event": "push", "guard": "not locked", "tone": "pass"},
        {"from": "open", "to": "open", "event": "wind", "guard": "it stays open"},
        {"from": "shut", "to": "locked", "event": "turn the key"},
        {"from": "open", "to": "gone", "event": "taken down", "tone": "fail"},
    ],
}

NESTED = {
    "type": "state",
    "title": "Nested",
    "desc": "A state with two states inside it.",
    "states": [
        {"id": "start", "initial": True, "col": 0, "row": 0},
        {"id": "work", "text": "Working\nTwo steps inside", "col": 1, "row": 0, "kind": "ai"},
        {"id": "inner_start", "initial": True, "col": 0, "row": 0, "parent": "work"},
        {"id": "first", "text": "First step", "col": 1, "row": 0, "kind": "ai", "parent": "work"},
        {
            "id": "second",
            "text": "Second step",
            "col": 2,
            "row": 0,
            "kind": "check",
            "parent": "work",
        },
        {"id": "after", "text": "After\nOutside the box", "col": 1, "row": 1, "kind": "you"},
        {"id": "end", "final": True, "col": 2, "row": 1},
    ],
    "transitions": [
        {"from": "start", "to": "work"},
        {"from": "inner_start", "to": "first"},
        {"from": "first", "to": "second", "event": "done"},
        {"from": "second", "to": "after", "event": "leave early"},
        {"from": "work", "to": "after", "event": "all done", "route": "vh"},
        {"from": "after", "to": "end"},
    ],
}


def spec(**change):
    out = copy.deepcopy(SPEC)
    out.update(change)
    return out


class StateTest(unittest.TestCase):
    def test_every_state_draws_with_its_words(self):
        svg = draw(SPEC, "light")
        for text in (
            "Shut",
            "Nobody walks through",
            "Open",
            "People walk through",
            "Locked",
            "Only a key opens it",
            "YOU",
            "AI",
            "THE HOUSE",
        ):
            self.assertIn(text, words(svg))
        root = ET.fromstring(svg)
        self.assertEqual(root.get("role"), "img")
        self.assertTrue(root.get("viewBox"))
        self.assertEqual(root.find(f"{NS}title").text, "A door")
        self.assertEqual(len(groups(svg, "state")), 3, "each state is the state file")
        self.assertTrue(groups(svg, "home"), "the icon a state names is its file")

    def test_one_filled_initial_dot_and_a_final_ring_with_a_dot(self):
        svg = draw(SPEC, "light")
        (start,) = groups(svg, "initial-state")
        self.assertNotIn(start.find(f".//{NS}path").get("fill"), (None, "none"), "a filled dot")
        (end,) = groups(svg, "final-state")
        ring, *_, inner = end.iter(f"{NS}path")
        self.assertIsNone(ring.get("fill"), "the outer circle is a ring")
        self.assertNotIn(inner.get("fill"), (None, "none"), "a filled dot inside")
        r_ring, r_dot = (max(numbers(p.get("d"))[0::2]) - 64 for p in (ring, inner))
        self.assertLess(r_dot, r_ring)

    def test_an_arrow_takes_its_tone_or_the_accent_of_its_state(self):
        svg = draw(SPEC, "light")
        stroke = [g.get("stroke") for g in groups(svg, "straight-pulse")]
        self.assertEqual(stroke[1], assets.COLORS["cyan"], "a pass is cyan")
        self.assertEqual(stroke[4], assets.COLORS["pink"], "a fail is pink")
        self.assertEqual(stroke[3], assets.COLORS["blue"], "it leaves a state of you: blue")

    def test_a_label_shows_the_event_and_the_guard(self):
        self.assertIn("push [not locked]", words(draw(SPEC, "light")))
        self.assertIn("turn the key", words(draw(SPEC, "light")))

    def test_a_self_transition_loops_back_to_the_same_state(self):
        svg = draw(SPEC, "light")
        left, top, right, _ = boxes(svg, SPEC)["open"]
        loops = [d for d in arrows(svg) if abs(d[1] - top) < 1 and abs(d[-1] - top) < 1]
        self.assertEqual(len(loops), 1, "one arrow leaves the top and comes back to it")
        d = loops[0]
        self.assertTrue(left < d[0] < right and left < d[-2] < right)
        self.assertLess(min(d[1::2]), top, "it reaches out above the state")
        self.assertIn("wind [it stays open]", words(svg))

    def test_children_sit_inside_the_parent_and_a_transition_leaves_it(self):
        svg = draw(NESTED, "dark")
        box = boxes(svg, NESTED)
        outer = box["work"]
        for child in ("first", "second"):
            lft, t, r, b = box[child]
            self.assertTrue(
                outer[0] < lft and r < outer[2] and outer[1] < t and b < outer[3], child
            )
        after = box["after"]
        self.assertGreater(after[1], outer[3], "the state outside is below the box")
        ends = [d[-2:] for d in arrows(svg)]
        self.assertTrue(
            any(abs(y - after[1]) < 1 for _, y in ends), "an arrow reaches the outside state"
        )
        second = box["second"]
        leaving = [
            d
            for d in arrows(svg)
            if second[0] <= d[0] <= second[2]
            and abs(d[1] - second[3]) < 1
            and abs(d[-1] - after[1]) < 1
        ]
        self.assertEqual(len(leaving), 1, "a child's transition crosses the parent's border")
        self.assertEqual(len(groups(svg, "initial-state")), 2, "the parent has its own initial dot")

    def test_light_and_dark_both_draw(self):
        light, dark = draw(SPEC, "light"), draw(SPEC, "dark")
        self.assertNotEqual(light, dark)
        self.assertIn("#ffffff", light)
        self.assertIn("#0d1117", dark)

    def test_a_bad_spec_says_what_is_wrong(self):
        states = SPEC["states"]
        cases = [
            (spec(transitions=[{"from": "shut", "to": "nowhere"}]), "nowhere"),
            (spec(states=[*states[:1], dict(states[1], kind="robot"), *states[2:]]), "kind"),
            (spec(states=[*states[:1], dict(states[1], icon="rocket"), *states[2:]]), "rocket"),
            (spec(states=[*states[:1], dict(states[1], color="green"), *states[2:]]), "green"),
            (
                spec(states=[*states, {"id": "again", "initial": True, "col": 0, "row": 1}]),
                "two initial states",
            ),
            (
                spec(
                    states=[
                        *states,
                        {"id": "deep", "text": "Deep", "col": 0, "row": 0, "parent": "nested"},
                        {"id": "nested", "text": "Nested", "col": 0, "row": 0, "parent": "locked"},
                    ]
                ),
                "one level",
            ),
            (spec(transitions=[{"from": "shut", "to": "start"}]), "into the initial state"),
            (spec(transitions=[{"from": "gone", "to": "shut"}]), "leaves the final state"),
            (spec(title=""), "title"),
        ]
        for bad, says in cases:
            with self.subTest(says=says), self.assertRaises(ValueError) as err:
                draw(bad, "light")
            self.assertIn(says, str(err.exception))

    def test_a_wrong_type_gives_a_plain_error(self):
        states = SPEC["states"]
        cases = [
            spec(states=["shut"]),
            spec(states=[*states[:1], dict(states[1], text=7), *states[2:]]),
            spec(states=[*states[:1], dict(states[1], col="1"), *states[2:]]),
            spec(states=[*states[:1], dict(states[1], row=1.5), *states[2:]]),
            spec(transitions=["shut -> open"]),
            spec(transitions=[{"from": "shut", "to": "open", "event": 3}]),
            spec(transitions=[{"from": "shut", "to": "open", "guard": ["a"]}]),
            spec(names=["server"]),
            spec(title=5),
        ]
        for bad in cases:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                draw(bad, "light")

    def test_transitions_are_solid_and_run_their_dash(self):
        svg = draw(SPEC, "light")
        lines = groups(svg, "straight-pulse")
        self.assertEqual(len(lines), len(SPEC["transitions"]))
        for g in lines:
            line, dash = g.findall(f"{NS}path")[:2]
            self.assertIsNone(line.get("stroke-dasharray"), "the line itself is solid")
            self.assertEqual(dash.get("class"), "line", "its dash runs all the time")
        self.assertIn('class="run"', svg, "the states run their dash in turn")
        self.assertIn("prefers-reduced-motion:reduce", svg)
        self.assertNotIn("<marker", svg)
        root = ET.fromstring(svg)
        loose = [
            e for e in root if e.tag in (f"{NS}circle", f"{NS}ellipse", f"{NS}polygon", f"{NS}path")
        ]
        self.assertFalse(loose, "every shape is inside the group of its asset")

    def test_no_words_overlap_and_nothing_is_clipped(self):
        for name, found in (
            ("door", SPEC),
            ("nested", NESTED),
            ("task", json.loads(EXAMPLE.read_text())),
        ):
            for theme in ("light", "dark"):
                with self.subTest(diagram=name, theme=theme):
                    self.assert_clean(draw(found, theme), found)

    def assert_clean(self, svg, found):
        root = ET.fromstring(svg)
        x0, y0, w, h = (float(v) for v in root.get("viewBox").split())
        texts = []
        for e in root.iter(f"{NS}text"):
            size = float(e.get("font-size"))
            width = text_width(e.text or "", size, float(e.get("letter-spacing") or 0))
            x, y = float(e.get("x")), float(e.get("y"))
            left = x - width / 2 if e.get("text-anchor") == "middle" else x
            texts.append((left, y - size * 0.8, left + width, y + size * 0.25, e.text))
        for a in range(len(texts)):
            lft, t, r, b, text = texts[a]
            self.assertTrue(x0 <= lft and r <= x0 + w and y0 <= t and b <= y0 + h, text)
            for l2, t2, r2, b2, other in texts[a + 1 :]:
                self.assertFalse(lft < r2 and l2 < r and t < b2 and t2 < b, (text, other))
        # Labels sit apart from each other and from the leaf states.
        labels = [r for r in root.iter(f"{NS}rect") if r.get("rx") == "3"]
        parents = {s["parent"] for s in found["states"] if s.get("parent")}
        states = [v for k, v in boxes(svg, found).items() if k not in parents]

        def edges(r):
            x, y = float(r.get("x")), float(r.get("y"))
            return x, y, x + float(r.get("width")), y + float(r.get("height"))

        for i, f in enumerate(labels):
            lft, t, r, b = edges(f)
            for l2, t2, r2, b2 in [edges(o) for o in labels[i + 1 :]] + states:
                self.assertFalse(lft < r2 and l2 < r and t < b2 and t2 < b, "a label on a box")
        for d in arrows(svg):
            for x, y in zip(d[::2], d[1::2], strict=True):
                self.assertTrue(x0 <= x <= x0 + w and y0 <= y <= y0 + h, "an arrow is cut off")

    def test_the_task_lifecycle_example_draws(self):
        svg = draw(json.loads(EXAMPLE.read_text()), "light")
        for text in ("Analyzing", "Building the tickets", "At the gate", "A ready change"):
            self.assertIn(text, words(svg))


if __name__ == "__main__":
    unittest.main()
