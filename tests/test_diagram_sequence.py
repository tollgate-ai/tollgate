"""The sequence diagram: participants, messages, bars, and frames, drawn through
diagram.draw from the files of diagram/assets."""

import json
import re
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from diagram import assets, draw

NS = "{http://www.w3.org/2000/svg}"


def spec(**extra):
    base = {
        "type": "sequence",
        "title": "A call",
        "desc": "The driver asks the gate.",
        "names": {"server": "Your machine"},
        "participants": [
            {"id": "d", "text": "The driver", "kind": "server", "icon": "deploy"},
            {"id": "b", "text": "Builder", "kind": "ai"},
            {"id": "g", "text": "The gate", "kind": "check", "icon": "firewall"},
        ],
        "messages": [
            {"from": "d", "to": "b", "text": "build it"},
            {"from": "b", "to": "d", "text": "the try", "reply": True},
            {"from": "d", "to": "d", "text": "run the checks", "note": "on your machine"},
            {"from": "d", "to": "g", "text": "judge it"},
            {"from": "g", "to": "d", "text": "it passes", "reply": True, "tone": "pass"},
            {"from": "g", "to": "d", "text": "it fails", "reply": True, "tone": "fail"},
        ],
        "activations": [{"on": "d", "from": 0, "to": 5}, {"on": "g", "from": 3, "to": 5}],
        "frames": [
            {"kind": "loop", "from": 0, "to": 5, "label": "each try"},
            {
                "kind": "alt",
                "from": 4,
                "to": 5,
                "guards": [{"at": 4, "text": "tests pass"}, {"at": 5, "text": "else"}],
            },
        ],
    }
    base.update(extra)
    return base


def root(s, theme="light"):
    return ET.fromstring(draw(s, theme))


def words(r):
    return [e.text for e in r.iter(f"{NS}text")]


def groups(r, *names):
    return [g for g in r.iter(f"{NS}g") if g.get("data-asset") in names]


def coords(d):
    nums = [float(v) for v in re.findall(r"-?\d+(?:\.\d+)?", d)]
    return list(zip(nums[0::2], nums[1::2], strict=False))


def points(g):
    return [p for path in g.iter(f"{NS}path") for p in coords(path.get("d"))]


def bbox(g):
    pts = points(g)
    return (
        min(p[0] for p in pts),
        min(p[1] for p in pts),
        max(p[0] for p in pts),
        max(p[1] for p in pts),
    )


def message(r, n):
    """The line of message n: the first path of its connector."""
    return groups(r, "message", "reply")[n].find(f"{NS}path")


def lifeline_x(r, who):
    """The x of the dashes that a participant's lifeline draws on below its file."""
    order = [p["id"] for p in spec()["participants"]]
    dashes = [g for g in groups(r, "lifeline") if g.get("transform") is None]
    return coords(dashes[order.index(who)].find(f"{NS}path").get("d"))[0][0]


def text_at(r, s):
    e = next(e for e in r.iter(f"{NS}text") if e.text == s)
    return float(e.get("x")), float(e.get("y"))


def label_box(r, text):
    """The patch of page under the label of a message, found as the rect before its text."""
    kids = list(r)
    for i, e in enumerate(kids):
        if e.tag == f"{NS}text" and e.text == text and kids[i - 1].tag == f"{NS}rect":
            rect = kids[i - 1]
            x, y = float(rect.get("x")), float(rect.get("y"))
            return x, y, x + float(rect.get("width")), y + float(rect.get("height"))
    raise AssertionError(f"no label '{text}'")


def inside(box, x, y):
    return box[0] < x < box[2] and box[1] < y < box[3]


TEXTS = [m["text"] for m in spec()["messages"]]


class SequenceTest(unittest.TestCase):
    def test_every_element_draws_with_its_words(self):
        r = root(spec())
        found = " ".join(words(r))
        for s in (
            "The driver",
            "Builder",
            "The gate",
            "YOUR MACHINE",
            "AI",
            "CHECK",
            "build it",
            "the try",
            "run the checks",
            "on your machine",
            "judge it",
            "it passes",
            "it fails",
            "loop",
            "each try",
            "alt",
            "[tests pass]",
            "[else]",
        ):
            self.assertIn(s, found)
        heads = [g for g in groups(r, "lifeline") if g.get("transform")]
        self.assertEqual(len(heads), 3, "one lifeline file for each participant")
        self.assertEqual(
            {"deploy", "firewall"} - {g.get("data-asset") for g in r.iter(f"{NS}g")}, set()
        )
        self.assertEqual(r.get("role"), "img")

    def test_a_reply_is_dashed_with_an_open_head_and_a_call_is_solid_and_filled(self):
        r = root(spec())
        call, reply = groups(r, "message", "reply")[:2]
        self.assertEqual(call.get("data-asset"), "message")
        line, *_, head = call.findall(f"{NS}path")
        self.assertIsNone(line.get("stroke-dasharray"))
        self.assertNotIn(head.get("fill"), (None, "none"), "a call's head is filled")
        self.assertEqual(reply.get("data-asset"), "reply")
        line, *_, head = reply.findall(f"{NS}path")
        self.assertTrue(line.get("stroke-dasharray"))
        self.assertIn(head.get("fill"), (None, "none"), "a reply's head is open")

    def test_a_message_takes_its_tone_or_the_accent_of_its_sender(self):
        r = root(spec())
        stroke = [g.get("stroke") for g in groups(r, "message", "reply")]
        self.assertEqual(stroke[4], assets.COLORS["cyan"], "a pass is cyan")
        self.assertEqual(stroke[5], assets.COLORS["pink"], "a fail is pink")
        self.assertEqual(stroke[1], assets.COLORS["purple"], "the builder is ai: purple")

    def test_a_message_goes_from_one_lifeline_to_the_other(self):
        r = root(spec(activations=[]))
        pts = coords(message(r, 0).get("d"))
        self.assertAlmostEqual(pts[0][0], lifeline_x(r, "d"), delta=12)
        self.assertAlmostEqual(pts[-1][0], lifeline_x(r, "b"), delta=12)

    def test_a_message_on_a_bar_starts_at_the_side_of_the_bar(self):
        r = root(spec())
        (bar_d, _) = groups(r, "activation")
        _, _, right, _ = bbox(bar_d)
        start = coords(message(r, 0).get("d"))[0][0]
        self.assertAlmostEqual(start, right, delta=3)
        self.assertGreater(start, lifeline_x(r, "d"))

    def test_a_self_message_loops_back_to_the_same_lifeline(self):
        r = root(spec(activations=[]))
        pts = coords(message(r, 2).get("d"))
        x = lifeline_x(r, "d")
        self.assertAlmostEqual(pts[0][0], x, delta=12)
        self.assertAlmostEqual(pts[-1][0], x, delta=12)
        self.assertGreater(max(p[0] for p in pts), x + 20, "it goes out to the right")
        self.assertGreater(pts[-1][1], pts[0][1], "and comes back lower")

    def test_bars_sit_on_their_lifeline_over_their_messages(self):
        r = root(spec())
        bars = groups(r, "activation")
        self.assertEqual(len(bars), 2)
        lft, top, rr, bottom = bbox(bars[1])
        self.assertAlmostEqual((lft + rr) / 2, lifeline_x(r, "g"), delta=1)
        ys = [p[1] for n in (3, 4, 5) for p in coords(message(r, n).get("d"))]
        self.assertLess(top, min(ys))
        self.assertGreater(bottom, max(ys))
        self.assertGreater(
            top,
            max(p[1] for p in coords(message(r, 1).get("d"))),
            "the bar starts after the messages before it",
        )

    def test_a_bar_inside_another_sits_to_its_right(self):
        r = root(
            spec(activations=[{"on": "d", "from": 0, "to": 5}, {"on": "d", "from": 2, "to": 3}])
        )
        outer, inner = (bbox(g) for g in groups(r, "activation"))
        self.assertGreater((inner[0] + inner[2]) / 2, (outer[0] + outer[2]) / 2)
        self.assertGreater(inner[1], outer[1])
        self.assertLess(inner[3], outer[3])

    def test_frames_hold_their_messages_and_show_label_and_guards(self):
        r = root(spec())
        loop, alt = (bbox(g) for g in groups(r, "frame-tab-wide"))
        for box, rows in ((loop, range(6)), (alt, (4, 5))):
            for n in rows:
                for x, y in coords(message(r, n).get("d")):
                    self.assertTrue(inside(box, x, y), n)
                x0, y0, x1, y1 = label_box(r, TEXTS[n])
                self.assertTrue(inside(box, x0, y0) and inside(box, x1, y1), n)
        self.assertLess(loop[0], alt[0], "the loop holds the alt")
        self.assertGreater(loop[2], alt[2])
        self.assertTrue(inside(loop, *text_at(r, "each try")))
        self.assertTrue(inside(loop, *text_at(r, "loop")))
        for s in ("alt", "[tests pass]", "[else]"):
            self.assertTrue(inside(alt, *text_at(r, s)), s)
        (divider,) = groups(r, "association")
        y = coords(divider.find(f"{NS}path").get("d"))[0][1]
        self.assertLess(max(p[1] for p in coords(message(r, 4).get("d"))), y)
        self.assertLess(y, label_box(r, "it fails")[1], "the divider is above the else part")

    def test_labels_never_overlap(self):
        long = spec(
            messages=[
                {"from": "d", "to": "b", "text": "a very long label that needs a lot of room"},
                {"from": "b", "to": "b", "text": "another long label beside its loop"},
                {"from": "b", "to": "g", "text": "and one more long label to the gate"},
            ],
            activations=[],
            frames=[],
        )
        r = root(long)
        boxes = [label_box(r, m["text"]) for m in long["messages"]]
        lines = [lifeline_x(r, w) for w in ("d", "b", "g")]
        for x0, _, x1, _ in boxes:
            for x in lines:
                self.assertFalse(x0 < x < x1, "a label crosses a lifeline")
        vb = [float(v) for v in r.get("viewBox").split()]
        for x0, y0, x1, y1 in boxes:
            self.assertTrue(vb[0] < x0 and x1 < vb[0] + vb[2] and vb[1] < y0 and y1 < vb[1] + vb[3])

    def test_the_messages_run_and_the_files_take_turns(self):
        svg = draw(spec(), "light")
        r = ET.fromstring(svg)
        for g in groups(r, "message", "reply"):
            self.assertIn("line", [p.get("class") for p in g.iter(f"{NS}path")])
        self.assertIn('class="run"', svg, "the lifelines and bars run their dash in turn")
        self.assertIn("prefers-reduced-motion:reduce", svg)
        self.assertNotIn("<marker", svg)
        self.assertNotIn("Gradient", svg)

    def test_light_and_dark_both_draw(self):
        light, dark = draw(spec(), "light"), draw(spec(), "dark")
        self.assertNotEqual(light, dark)
        for svg in (light, dark):
            r = ET.fromstring(svg)
            self.assertEqual(r.get("aria-labelledby"), "title desc")
            self.assertFalse(r.findall(f".//{NS}script"))

    def test_a_bad_spec_says_what_is_wrong(self):
        good = spec()
        cases = [
            ({"participants": []}, "no participants"),
            ({"messages": [{"from": "d", "to": "x", "text": "hi"}]}, "not a participant"),
            ({"participants": [dict(good["participants"][0], kind="robot")]}, "kind must be"),
            ({"participants": [dict(good["participants"][0], icon="rocket")]}, "no asset 'rocket'"),
            ({"participants": [dict(good["participants"][0], color="green")]}, "no colour 'green'"),
            ({"frames": [{"kind": "loop", "from": 2, "to": 9}]}, "numbered 0 to 5"),
            ({"frames": [{"kind": "par", "from": 0, "to": 1}]}, "kind must be one of"),
            (
                {
                    "frames": [
                        {"kind": "loop", "from": 0, "to": 3},
                        {"kind": "opt", "from": 2, "to": 5},
                    ]
                },
                "cross",
            ),
            ({"activations": [{"on": "x", "from": 0, "to": 1}]}, "not a participant"),
            ({"activations": [{"on": "d", "from": 2, "to": 9}]}, "numbered 0 to 5"),
            (
                {
                    "messages": [{"from": "d", "to": "b", "text": "hi", "tone": "ok"}],
                    "activations": [],
                    "frames": [],
                },
                "tone",
            ),
        ]
        for bad, says in cases:
            with self.subTest(says=says), self.assertRaises(ValueError) as err:
                draw(dict(good, **bad), "light")
            self.assertIn(says, str(err.exception))

    def test_a_wrong_type_is_a_plain_error(self):
        good = spec()
        p0, m0 = good["participants"][0], good["messages"][0]
        cases = [
            ({"participants": ["d"]}, "participant 0 must be an object"),
            ({"participants": {"d": "x"}}, "'participants' must be a list"),
            ({"participants": [dict(p0, text=5)]}, "'text' must be words"),
            ({"participants": [dict(p0, color=5)]}, "'color' must be words"),
            ({"names": ["server"]}, "'names' must be an object"),
            ({"messages": [dict(m0, text=7)]}, "'text' must be words"),
            ({"messages": ["d to b"]}, "message 0 must be an object"),
            ({"activations": [{"on": "d", "from": "0", "to": 1}]}, "a whole number"),
            ({"activations": ["d"]}, "activation 0 must be an object"),
            ({"frames": [{"kind": "loop", "from": 0, "to": 1, "label": 3}]}, "'label' must be"),
            (
                {"frames": [{"kind": "opt", "from": 0, "to": 1, "guards": ["ok"]}]},
                "guard 0 must be an object",
            ),
            (
                {"frames": [{"kind": "opt", "from": 0, "to": 1, "guards": [{"at": 0, "text": 1}]}]},
                "'text' must be words",
            ),
            ({"frames": [{"kind": "loop", "from": 0.5, "to": 1}]}, "a whole number"),
        ]
        for bad, says in cases:
            with self.subTest(says=says), self.assertRaises(ValueError) as err:
                draw(dict(good, **bad), "light")
            self.assertIn(says, str(err.exception))

    def test_the_example_draws_in_both_themes(self):
        path = Path(__file__).resolve().parent.parent / "docs/diagrams/src/one-ticket-sequence.json"
        example = json.loads(path.read_text())
        for theme in ("light", "dark"):
            r = root(example, theme)
            self.assertEqual(len(groups(r, "message", "reply")), len(example["messages"]))
            self.assertEqual(len(groups(r, "activation")), len(example["activations"]))
            self.assertIn("The gate", words(r))


if __name__ == "__main__":
    unittest.main()
