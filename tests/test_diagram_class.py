"""The class diagram kind: classes on the "class" file in three compartments, the six UML
relations on their relation files, multiplicity and roles at the ends, and a label."""

import copy
import json
import re
import unittest
import xml.etree.ElementTree as ET
from itertools import pairwise
from pathlib import Path

from diagram import assets, draw, look
from diagram.look import THEMES, text_width

EXAMPLE = Path(__file__).resolve().parent.parent / "docs" / "diagrams" / "src" / "plan-model.json"

NS = "{http://www.w3.org/2000/svg}"
BOXES = ("class", "entity")


def words(svg):
    return " ".join(e.text or "" for e in ET.fromstring(svg).iter(f"{NS}text"))


def numbers(d):
    return [float(v) for v in re.findall(r"-?\d+(?:\.\d+)?", d)]


def points(d):
    n = numbers(d)
    return list(zip(n[::2], n[1::2], strict=True))


def subpaths(d):
    """The pieces of a path that each start with M, as lists of points."""
    return [points(part) for part in re.split(r"(?=M)", d) if part.strip()]


def top(svg):
    """The groups the drawing places, in its order: one for each asset."""
    return [g for g in ET.fromstring(svg) if g.tag == f"{NS}g" and g.get("data-asset")]


def items(spec):
    return spec["classes"] if spec["type"] == "class" else spec["tables"]


def box_groups(svg, spec):
    """Each box's group, by id: the boxes are drawn in the order of the spec."""
    found = [g for g in top(svg) if g.get("data-asset") in BOXES]
    return {b["id"]: g for b, g in zip(items(spec), found, strict=True)}


def outline_of(group):
    """The outline of a box file as (left, top, right, bottom): the box of its first path."""
    xs, ys = zip(*points(group.find(f".//{NS}path").get("d")), strict=True)
    return min(xs), min(ys), max(xs), max(ys)


def outline(svg, spec, bid):
    return outline_of(box_groups(svg, spec)[bid])


def outlines(svg, spec):
    return {bid: outline_of(g) for bid, g in box_groups(svg, spec).items()}


def relations(svg, spec):
    """Each relation with its group, in the order of the spec."""
    found = [g for g in top(svg) if g.get("data-asset") in assets.ENDS]
    return list(zip(spec.get("relations", []), found, strict=True))


def ends_of(svg, spec, a, b):
    """The group drawn for the relation between two boxes."""
    (found,) = [g for r, g in relations(svg, spec) if r["from"] == a and r["to"] == b]
    return found


def line_of(group):
    """The route of a relation: its running line."""
    return next(p for p in group.iter(f"{NS}path") if p.get("class") == "line")


def heads(group):
    """The head paths of a relation: not its line, and not the faint copy of the line."""
    return [
        p
        for p in group.iter(f"{NS}path")
        if p.get("class") != "line" and p.get("stroke-opacity") is None
    ]


def dashed(group):
    """A dashed line has a dash of its own; the running dash has a pathLength."""
    return any(
        p.get("stroke-dasharray") and not p.get("pathLength") for p in group.iter(f"{NS}path")
    )


def on_side(p, box, tol=0.6):
    x, y = p
    lft, t, r, b = box
    inside = lft - tol <= x <= r + tol and t - tol <= y <= b + tol
    return inside and min(abs(x - lft), abs(x - r), abs(y - t), abs(y - b)) <= tol


def touch(group, box, near):
    """The point of the relation on the side of `box` that is closest to `near`, or None."""
    found = [q for p in group.iter(f"{NS}path") for q in points(p.get("d")) if on_side(q, box)]
    return min(found, key=lambda q: abs(q[0] - near[0]) + abs(q[1] - near[1]), default=None)


def tips(group, boxes, rel):
    """Where the relation meets its two boxes: (at "from", at "to"). Both must exist."""
    route = points(line_of(group).get("d"))
    a = touch(group, boxes[rel["from"]], route[0])
    b = touch(group, boxes[rel["to"]], route[-1])
    return a, b


def near(paths, point, other):
    """The head paths closer to `point` than to `other`."""

    def dist(p, q):
        pts = points(p.get("d"))
        cx, cy = sum(x for x, _ in pts) / len(pts), sum(y for _, y in pts) / len(pts)
        return abs(cx - q[0]) + abs(cy - q[1])

    return [p for p in paths if dist(p, point) < dist(p, other)]


def shape_of(paths, level):
    """(rings, bars, feet) of an end: a ring is a curved path; a bar crosses the line; a foot
    is a slanted stroke. `level` says the line runs left and right."""
    rings = bars = feet = 0
    for p in paths:
        if "C" in p.get("d"):
            rings += 1
            continue
        for part in subpaths(p.get("d")):
            for (x1, y1), (x2, y2) in pairwise(part):
                dx, dy = abs(x2 - x1) > 0.5, abs(y2 - y1) > 0.5
                if dx and dy:
                    feet += 1
                elif (dy and level) or (dx and not level):
                    bars += 1
    return rings, bars, feet


SPEC = {
    "type": "class",
    "title": "Shapes",
    "desc": "Shapes on a canvas, drawn by a painter.",
    "names": {"server": "Storage"},
    "classes": [
        {
            "id": "shape",
            "name": "Shape",
            "abstract": True,
            "col": 1,
            "row": 0,
            "kind": "ai",
            "fields": ["name: str"],
            "methods": ["area() float"],
        },
        {
            "id": "drawable",
            "name": "Drawable",
            "stereotype": "interface",
            "col": 2,
            "row": 0,
            "kind": "check",
            "methods": ["draw(canvas)"],
        },
        {
            "id": "circle",
            "name": "Circle",
            "col": 1,
            "row": 1,
            "kind": "ai",
            "fields": ["radius: float"],
        },
        {
            "id": "canvas",
            "name": "Canvas",
            "col": 0,
            "row": 0,
            "kind": "you",
            "fields": ["width: int", "height: int"],
            "methods": ["clear()"],
        },
        {
            "id": "layer",
            "name": "Layer",
            "col": 0,
            "row": 1,
            "kind": "server",
            "icon": "folder",
            "fields": ["order: int"],
        },
        {
            "id": "painter",
            "name": "Painter",
            "col": 2,
            "row": 1,
            "kind": "advisor",
            "methods": ["paint(shape)"],
        },
    ],
    "relations": [
        {"from": "circle", "to": "shape", "type": "inherits"},
        {"from": "shape", "to": "drawable", "type": "implements"},
        {
            "from": "canvas",
            "to": "layer",
            "type": "owns",
            "ends": ["1", "1..*"],
            "roles": ["", "layers"],
        },
        {"from": "canvas", "to": "shape", "type": "has", "ends": ["1", "0..*"]},
        {"from": "painter", "to": "drawable", "type": "uses", "label": "calls"},
        {"from": "layer", "to": "circle", "type": "association", "arrow": True, "label": "shows"},
    ],
}


def spec(**change):
    out = copy.deepcopy(SPEC)
    out.update(change)
    return out


class ClassTest(unittest.TestCase):
    def test_every_class_draws_its_name_fields_and_methods(self):
        svg = draw(SPEC, "light")
        for text in (
            "Shape",
            "name: str",
            "area() float",
            "Circle",
            "radius: float",
            "Canvas",
            "clear()",
            "Painter",
            "paint(shape)",
            "AI",
            "YOU",
            "STORAGE",
        ):
            self.assertIn(text, words(svg))
        self.assertIn("«interface»", words(svg), "a stereotype in guillemets")
        root = ET.fromstring(svg)
        self.assertEqual(root.get("role"), "img")
        self.assertEqual(root.find(f"{NS}title").text, "Shapes")

    def test_an_abstract_class_has_its_name_in_italics(self):
        root = ET.fromstring(draw(SPEC, "light"))
        italic = [e.text for e in root.iter(f"{NS}text") if e.get("font-style") == "italic"]
        self.assertEqual(italic, ["Shape"])

    def test_each_class_is_the_class_file_in_three_compartments_holding_its_lines(self):
        # Every class draws all three compartments of the file; a class with no fields or no
        # methods shows that compartment empty.
        svg = draw(SPEC, "light")
        groups = box_groups(svg, SPEC)
        texts = [
            (e.text, float(e.get("x")), float(e.get("y")))
            for e in ET.fromstring(svg).iter(f"{NS}text")
        ]
        for c in SPEC["classes"]:
            with self.subTest(cls=c["id"]):
                g = groups[c["id"]]
                self.assertEqual(g.get("data-asset"), "class")
                rect, *dividers = subpaths(g.find(f".//{NS}path").get("d"))
                lft, t, r, b = outline_of(g)
                self.assertEqual(len(rect), 4, "the outline of the box")
                self.assertEqual(len(dividers), 2, "name, fields, methods")
                (y1, y2) = sorted(d[0][1] for d in dividers)
                for d in dividers:
                    self.assertEqual({round(x, 1) for x, _ in d}, {round(lft, 1), round(r, 1)})
                mine = [(s, y) for s, x, y in texts if lft < x < r and t < y < b]

                def lines(a, z, mine=mine):
                    return [s for s, y in mine if a < y < z]

                self.assertIn(c["name"], lines(t, y1), "the name in the top compartment")
                self.assertEqual(lines(y1, y2), c.get("fields", []))
                self.assertEqual(lines(y2, b), c.get("methods", []))

    def test_each_relation_has_its_uml_line_and_end(self):
        svg = draw(SPEC, "light")
        boxes = outlines(svg, SPEC)
        cases = [  # from, to, file, dashed, end at "from", end at "to"
            ("circle", "shape", "inheritance", False, None, "hollow triangle"),
            ("shape", "drawable", "realization", True, None, "hollow triangle"),
            ("canvas", "layer", "association", False, "filled diamond", None),
            ("canvas", "shape", "association", False, "hollow diamond", None),
            ("painter", "drawable", "dependency", True, None, "open arrow"),
            ("layer", "circle", "directed", False, None, "open arrow"),
        ]

        def kind(paths):
            if not paths:
                return None
            (path,) = paths
            closed = path.get("d").rstrip().endswith("Z")
            filled = path.get("fill") not in (None, "none")
            if not closed:
                return "open arrow"
            corners = len(points(path.get("d")))
            shape = "diamond" if corners == 4 else "triangle"
            return f"{'filled' if filled else 'hollow'} {shape}"

        rels = {(r["from"], r["to"]): r for r in SPEC["relations"]}
        for a, b, file, dash, start, end in cases:
            with self.subTest(relation=f"{a} -> {b}"):
                g = ends_of(svg, SPEC, a, b)
                self.assertEqual(g.get("data-asset"), file)
                self.assertEqual(dashed(g), dash)
                at_from, at_to = tips(g, boxes, rels[(a, b)])
                self.assertIsNotNone(at_from, "the line starts on its box")
                self.assertIsNotNone(at_to, "the line ends on its box")
                self.assertEqual(kind(near(heads(g), at_from, at_to)), start)
                self.assertEqual(kind(near(heads(g), at_to, at_from)), end)
        plain = spec(relations=[{"from": "layer", "to": "circle", "type": "association"}])
        ((_, g),) = relations(draw(plain, "light"), plain)
        self.assertEqual(
            (g.get("data-asset"), heads(g)), ("association", []), "no arrow by default"
        )

    def test_the_ends_touch_the_class_they_belong_to(self):
        svg = draw(SPEC, "light")
        boxes = outlines(svg, SPEC)
        g = ends_of(svg, SPEC, "circle", "shape")
        (triangle,) = heads(g)
        lft, _, r, b = boxes["shape"]
        self.assertTrue(
            any(lft <= x <= r and abs(y - b) < 0.6 for x, y in points(triangle.get("d"))),
            "the triangle sits on the parent",
        )
        g = ends_of(svg, SPEC, "canvas", "layer")
        (diamond,) = heads(g)
        lft, _, r, b = boxes["canvas"]
        self.assertTrue(
            any(lft <= x <= r and abs(y - b) < 0.6 for x, y in points(diamond.get("d"))),
            "the diamond sits on the whole",
        )

    def test_multiplicity_and_role_sit_by_their_end(self):
        svg = draw(SPEC, "light")
        boxes = outlines(svg, SPEC)
        rel = SPEC["relations"][2]
        at_from, at_to = tips(ends_of(svg, SPEC, "canvas", "layer"), boxes, rel)
        found = [
            (e.text, float(e.get("x")), float(e.get("y")))
            for e in ET.fromstring(svg).iter(f"{NS}text")
        ]
        for text, (px, py) in (("1", at_from), ("layers 1..*", at_to)):
            with self.subTest(text=text):
                gap = min(abs(x - px) + abs(y - py) for s, x, y in found if s == text)
                self.assertLess(gap, 40, "beside its end of the line")
        self.assertIn("calls", words(svg))
        self.assertIn("shows", words(svg))

    def test_no_line_crosses_a_class(self):
        for name, found in (("shapes", SPEC), ("example", json.loads(EXAMPLE.read_text()))):
            with self.subTest(diagram=name):
                assert_lines_clear(self, draw(found, "light"), found)

    def test_every_class_is_drawn_in_the_accent_of_its_kind(self):
        svg = draw(SPEC, "dark")
        for c in SPEC["classes"]:
            with self.subTest(cls=c["id"]):
                stroke = box_groups(svg, SPEC)[c["id"]].find(f"{NS}g").get("stroke")
                self.assertEqual(stroke, assets.color_of(look.KINDS[c.get("kind", "neutral")]))

    def test_light_and_dark_both_draw(self):
        light, dark = draw(SPEC, "light"), draw(SPEC, "dark")
        self.assertNotEqual(light, dark)
        self.assertIn(THEMES["light"]["page"], light)
        self.assertIn(THEMES["dark"]["page"], dark)

    def test_a_bad_spec_says_what_is_wrong(self):
        classes = SPEC["classes"]
        cases = [
            (spec(relations=[{"from": "shape", "to": "nowhere", "type": "uses"}]), "nowhere"),
            (spec(relations=[{"from": "shape", "to": "circle", "type": "likes"}]), "likes"),
            (
                spec(relations=[{"from": "shape", "to": "circle", "type": "uses", "ends": ["1"]}]),
                "ends",
            ),
            (spec(classes=[dict(classes[0], kind="robot"), *classes[1:]]), "kind"),
            (spec(classes=[dict(classes[0], icon="rocket"), *classes[1:]]), "rocket"),
            (spec(classes=[dict(classes[0], color="green"), *classes[1:]]), "green"),
            (spec(classes=[*classes, dict(classes[0], id="again")]), "share col"),
            (spec(classes=[*classes, dict(classes[1])]), "two classes"),
            (spec(classes=[dict(classes[0], name=""), *classes[1:]]), "name"),
            (spec(classes=[]), "no classes"),
            (spec(title=""), "title"),
        ]
        for bad, says in cases:
            with self.subTest(says=says), self.assertRaises(ValueError) as err:
                draw(bad, "light")
            self.assertIn(says, str(err.exception))

    def test_a_class_cannot_inherit_from_itself_or_in_a_circle(self):
        rels = SPEC["relations"]
        cases = [
            (
                spec(relations=[*rels, {"from": "shape", "to": "shape", "type": "inherits"}]),
                "itself",
            ),
            (
                spec(
                    relations=[*rels, {"from": "drawable", "to": "drawable", "type": "implements"}]
                ),
                "itself",
            ),
            (
                spec(relations=[*rels, {"from": "shape", "to": "circle", "type": "inherits"}]),
                "circle",
            ),
            (
                spec(relations=[*rels, {"from": "drawable", "to": "circle", "type": "implements"}]),
                "circle",
            ),
        ]
        for bad, says in cases:
            with self.subTest(bad=bad["relations"][-1]), self.assertRaises(ValueError) as err:
                draw(bad, "light")
            self.assertIn(says, str(err.exception))

    def test_a_class_may_hold_or_know_itself(self):
        for kind in ("association", "owns"):
            with self.subTest(kind=kind):
                draw(
                    spec(
                        relations=[
                            *SPEC["relations"],
                            {"from": "layer", "to": "layer", "type": kind},
                        ]
                    ),
                    "light",
                )

    def test_a_wrong_type_gives_a_plain_error(self):
        classes = SPEC["classes"]
        cases = [
            spec(classes=["Shape"]),
            spec(classes=[dict(classes[0], fields="name"), *classes[1:]]),
            spec(classes=[dict(classes[0], methods=[3]), *classes[1:]]),
            spec(classes=[dict(classes[0], col="1"), *classes[1:]]),
            spec(classes=[dict(classes[0], abstract="yes"), *classes[1:]]),
            spec(classes=[dict(classes[0], color=3), *classes[1:]]),
            spec(relations=["shape -> circle"]),
            spec(relations=[{"from": "shape", "to": "circle", "type": "uses", "label": 3}]),
            spec(relations=[{"from": "shape", "to": "circle", "type": "uses", "ends": "1"}]),
            spec(names=["server"]),
            spec(title=5),
        ]
        for bad in cases:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                draw(bad, "light")

    def test_no_words_overlap_and_nothing_is_clipped(self):
        for name, found in (("shapes", SPEC), ("example", json.loads(EXAMPLE.read_text()))):
            for theme in ("light", "dark"):
                with self.subTest(diagram=name, theme=theme):
                    assert_clean(self, draw(found, theme), found)

    def test_the_plan_model_example_draws(self):
        svg = draw(json.loads(EXAMPLE.read_text()), "light")
        for text in ("Plan", "Ticket", "Item", "must: bool"):
            self.assertIn(text, words(svg))


def assert_lines_clear(test, svg, spec):
    """No line passes over a box other than the two it joins."""
    boxes = outlines(svg, spec)
    for rel, g in relations(svg, spec):
        pts = points(line_of(g).get("d"))
        for bid, (lft, t, r, b) in boxes.items():
            if bid in (rel["from"], rel["to"]):
                continue
            for (x1, y1), (x2, y2) in pairwise(pts):
                inside = (
                    min(x1, x2) < r and max(x1, x2) > lft and min(y1, y2) < b and max(y1, y2) > t
                )
                test.assertFalse(inside, f"{rel['from']} -> {rel['to']} crosses {bid}")


def assert_clean(test, svg, spec):
    """No two words overlap, no label sits on a box, and nothing is cut off."""
    root = ET.fromstring(svg)
    x0, y0, w, h = (float(v) for v in root.get("viewBox").split())
    spans = []
    for e in root.iter(f"{NS}text"):
        size = float(e.get("font-size"))
        width = text_width(e.text or "", size, float(e.get("letter-spacing") or 0))
        x, y = float(e.get("x")), float(e.get("y"))
        anchor = e.get("text-anchor")
        left = x - width / 2 if anchor == "middle" else x - width if anchor == "end" else x
        spans.append((left, y - size * 0.8, left + width, y + size * 0.25, e.text))
    for a in range(len(spans)):
        lft, t, r, b, text = spans[a]
        test.assertTrue(x0 <= lft and r <= x0 + w and y0 <= t and b <= y0 + h, text)
        for l2, t2, r2, b2, other in spans[a + 1 :]:
            test.assertFalse(lft < r2 and l2 < r and t < b2 and t2 < b, (text, other))

    def edges(rect):
        x, y = float(rect.get("x")), float(rect.get("y"))
        return x, y, x + float(rect.get("width")), y + float(rect.get("height"))

    # A label is the words of a line on a patch of the page.
    frames = [edges(r) for r in root.iter(f"{NS}rect") if r.get("fill-opacity") == ".9"]
    outer = list(outlines(svg, spec).values())
    for i, (lft, t, r, b) in enumerate(frames):
        for l2, t2, r2, b2 in frames[i + 1 :] + outer:
            test.assertFalse(lft < r2 and l2 < r and t < b2 and t2 < b, "a label on a box")
    # The words by an end stay off every box.
    for e in root.iter(f"{NS}text"):
        if e.get("class") != "end":
            continue
        size = float(e.get("font-size"))
        x, y = float(e.get("x")), float(e.get("y"))
        r_ = x + text_width(e.text, size)
        for l2, t2, r2, b2 in outer:
            test.assertFalse(
                x < r2 and l2 < r_ and y - size * 0.8 < b2 and t2 < y + size * 0.25,
                f"{e.text} sits on a box",
            )
    for _, g in relations(svg, spec):
        for p in g.iter(f"{NS}path"):
            for x, y in points(p.get("d")):
                test.assertTrue(x0 <= x <= x0 + w and y0 <= y <= y0 + h, "a line is cut off")


if __name__ == "__main__":
    unittest.main()
