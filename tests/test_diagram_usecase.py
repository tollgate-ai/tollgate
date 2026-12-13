"""The use case kind: actors, the use cases inside one system's border, plain
links, and «include» and «extend», drawn through diagram.draw."""

import copy
import json
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from diagram import assets, draw, look
from tests.test_diagram_c4 import assert_clean, box_of, drawn, holding, stroke_of, where, words

EXAMPLE = Path(__file__).resolve().parent.parent / "docs" / "diagrams" / "src" / "usecase.json"
NS = "{http://www.w3.org/2000/svg}"

SPEC = {
    "type": "usecase",
    "title": "A library",
    "desc": "A reader borrows a book; a clerk adds books.",
    "system": "The library",
    "actors": [
        {"id": "reader", "name": "Reader", "col": 0, "row": 0},
        {
            "id": "clerk",
            "name": "Clerk",
            "description": "Works at the desk",
            "col": 0,
            "row": 1,
            "kind": "advisor",
        },
    ],
    "cases": [
        {"id": "borrow", "name": "Borrow a book", "col": 1, "row": 0},
        {"id": "card", "name": "Show a card", "col": 2, "row": 0, "kind": "check"},
        {"id": "late", "name": "Pay a fine", "col": 2, "row": 1, "kind": "advisor"},
        {"id": "add", "name": "Add a book", "col": 1, "row": 1},
    ],
    "links": [
        {"from": "reader", "to": "borrow"},
        {"from": "clerk", "to": "add"},
        {"from": "borrow", "to": "card", "type": "include"},
        {"from": "late", "to": "borrow", "type": "extend"},
    ],
}


def spec(**change):
    out = copy.deepcopy(SPEC)
    out.update(change)
    return out


class UseCaseTest(unittest.TestCase):
    def test_actors_and_cases_draw_with_their_words(self):
        svg = draw(SPEC, "light")
        for text in (
            "Reader",
            "Clerk",
            "Works at the desk",
            "Borrow a book",
            "Show a card",
            "Pay a fine",
            "Add a book",
            "The library",
        ):
            self.assertIn(text, words(svg))
        root = ET.fromstring(svg)
        self.assertEqual(root.find(f"{NS}title").text, "A library")
        self.assertEqual(len(drawn(svg, "actor")), 2, "an actor is the actor file")
        self.assertEqual(len(drawn(svg, "use-case")), 4, "a use case is the use-case file")
        for case in ("Borrow a book", "Show a card", "Pay a fine", "Add a book"):
            holding(svg, "use-case", case)
        for actor in ("Reader", "Clerk"):
            x, y = where(svg, actor)
            self.assertTrue(
                any(
                    box_of(g)[0] < x < box_of(g)[2] and box_of(g)[3] < y
                    for g in drawn(svg, "actor")
                ),
                f"{actor} stands under its actor file",
            )

    def test_the_cases_sit_in_the_system_and_the_actors_outside(self):
        svg = draw(SPEC, "dark")
        (border,) = drawn(svg, "frame-box-wide")
        lft, t, r, b = box_of(border)
        for case in ("Borrow a book", "Show a card", "Pay a fine", "Add a book"):
            x, y = where(svg, case)
            self.assertTrue(lft < x < r and t < y < b, case)
        for actor in ("Reader", "Clerk"):
            x, _ = where(svg, actor)
            self.assertLess(x, lft, actor)

    def test_a_link_is_a_plain_line_and_include_and_extend_are_dashed_arrows(self):
        svg = draw(SPEC, "light")
        links = drawn(svg, "association")
        self.assertEqual(len(links), 2, "a link is the association file")
        for link in links:
            self.assertEqual(len(link.findall(f"{NS}path")), 2, "a line and its dash: no head")
        arrows = drawn(svg, "dependency")
        self.assertEqual(len(arrows), 2, "include and extend are the dependency file")
        for arrow in arrows:
            paths = arrow.findall(f"{NS}path")
            self.assertTrue(paths[0].get("stroke-dasharray"), "dashed")
            self.assertGreater(len(paths), 1, "with a head")
        self.assertNotIn("marker", svg)
        self.assertIn("«include»", words(svg))
        self.assertIn("«extend»", words(svg))

    def test_every_case_and_actor_takes_its_kind(self):
        svg = draw(SPEC, "light")
        accent = {k: assets.color_of(v) for k, v in look.KINDS.items()}
        for case, kind in (
            ("Borrow a book", "server"),
            ("Show a card", "check"),
            ("Pay a fine", "advisor"),
            ("Add a book", "server"),
        ):
            self.assertEqual(stroke_of(holding(svg, "use-case", case)), accent[kind], case)
        reader, clerk = sorted(drawn(svg, "actor"), key=lambda g: box_of(g)[1])
        self.assertEqual(stroke_of(reader), accent["you"], "an actor is you by default")
        self.assertEqual(stroke_of(clerk), accent["advisor"])

    def test_light_and_dark_both_draw(self):
        light, dark = draw(SPEC, "light"), draw(SPEC, "dark")
        self.assertIn("#ffffff", light)
        self.assertIn("#0d1117", dark)

    def test_a_bad_spec_says_what_is_wrong(self):
        cases = [
            (spec(links=[{"from": "reader", "to": "nobody"}]), "nobody"),
            (
                spec(links=[{"from": "reader", "to": "borrow", "type": "uses"}]),
                "type must be one of",
            ),
            (
                spec(links=[{"from": "reader", "to": "borrow", "type": "include"}]),
                "joins two use cases",
            ),
            (spec(links=[{"from": "borrow", "to": "add"}]), "joins an actor and a use case"),
            (spec(cases=[]), "no use cases"),
            (spec(system=""), "system"),
            (spec(actors=[dict(SPEC["actors"][0], kind="robot"), SPEC["actors"][1]]), "kind"),
            (spec(title=""), "title"),
            (
                spec(
                    actors=[*SPEC["actors"], {"id": "guest", "name": "Guest", "col": 2, "row": 2}],
                    cases=[*SPEC["cases"], {"id": "read", "name": "Read", "col": 1, "row": 3}],
                ),
                "actor 'guest' sits in the box of the system",
            ),
            (
                spec(
                    actors=[*SPEC["actors"], {"id": "guest", "name": "Guest", "col": 1, "row": 1}]
                ),
                "actor 'guest' sits in the box of the system",
            ),
        ]
        for bad, says in cases:
            with self.subTest(says=says), self.assertRaises(ValueError) as err:
                draw(bad, "light")
            self.assertIn(says, str(err.exception))

    def test_a_wrong_type_gives_a_plain_error(self):
        cases = [
            spec(actors="reader"),
            spec(cases=["borrow"]),
            spec(cases=[dict(SPEC["cases"][0], name=5)]),
            spec(actors=[dict(SPEC["actors"][0], row="0")]),
            spec(links=[["reader", "borrow"]]),
            spec(links=[{"from": "reader", "to": "borrow", "type": 1}]),
            spec(system=["The library"]),
        ]
        for bad in cases:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                draw(bad, "light")

    def test_no_words_overlap_and_nothing_is_clipped(self):
        for name, s in (("library", SPEC), ("example", json.loads(EXAMPLE.read_text()))):
            for theme in ("light", "dark"):
                with self.subTest(diagram=name, theme=theme):
                    assert_clean(self, draw(s, theme))

    def test_the_example_draws_tollgate(self):
        found = words(draw(json.loads(EXAMPLE.read_text()), "light"))
        for text in ("Tollgate", "You", "Approve a change"):
            self.assertIn(text, found)


if __name__ == "__main__":
    unittest.main()
