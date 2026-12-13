"""The ER diagram kind: tables on the "entity" file with their columns, types and keys,
and relationships with a crow's foot file at each table."""

import copy
import json
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from diagram import assets, draw, look
from diagram.look import THEMES
from tests.test_diagram_class import (
    NS,
    assert_clean,
    assert_lines_clear,
    box_groups,
    dashed,
    ends_of,
    heads,
    line_of,
    near,
    outline,
    outlines,
    points,
    relations,
    shape_of,
    subpaths,
    tips,
    words,
)

# Each end and its file: (rings, bars, feet) of its drawing.
ENDS = {
    "exactly one": ("one", (0, 2, 0)),
    "zero or one": ("zero-or-one", (1, 1, 0)),
    "one or many": ("one-or-many", (0, 1, 2)),
    "zero or many": ("zero-or-many", (1, 0, 2)),
}

EXAMPLE = (
    Path(__file__).resolve().parent.parent / "docs" / "diagrams" / "src" / "store-records.json"
)

SPEC = {
    "type": "er",
    "title": "A library",
    "desc": "Members borrow books; each loan has one book.",
    "names": {"server": "Library"},
    "tables": [
        {
            "id": "member",
            "name": "members",
            "col": 0,
            "row": 0,
            "kind": "you",
            "columns": [
                {"name": "id", "type": "int", "key": "pk"},
                {"name": "name", "type": "text"},
            ],
        },
        {
            "id": "loan",
            "name": "loans",
            "col": 1,
            "row": 0,
            "kind": "server",
            "columns": [
                {"name": "member", "type": "int", "key": "pk fk"},
                {"name": "book", "type": "int", "key": "pk fk"},
                {"name": "due", "type": "date"},
            ],
        },
        {
            "id": "book",
            "name": "books",
            "col": 2,
            "row": 0,
            "kind": "ai",
            "icon": "clipboard",
            "columns": [
                {"name": "id", "type": "int", "key": "pk"},
                {"name": "title", "type": "text"},
            ],
        },
        {
            "id": "card",
            "name": "cards",
            "col": 0,
            "row": 1,
            "kind": "check",
            "columns": [{"name": "member", "type": "int", "key": "pk fk"}],
        },
        {
            "id": "review",
            "name": "reviews",
            "col": 2,
            "row": 1,
            "kind": "advisor",
            "columns": [
                {"name": "book", "type": "int", "key": "fk"},
                {"name": "stars", "type": "int"},
            ],
        },
    ],
    "relations": [
        {
            "from": "member",
            "to": "loan",
            "ends": ["exactly one", "zero or many"],
            "label": "borrows",
        },
        {"from": "loan", "to": "book", "ends": ["one or many", "one"]},
        {"from": "member", "to": "card", "ends": ["one", "zero or one"], "label": "holds"},
        {"from": "book", "to": "review", "ends": ["exactly one", "many"]},
    ],
}


def spec(**change):
    out = copy.deepcopy(SPEC)
    out.update(change)
    return out


class ErTest(unittest.TestCase):
    def test_every_table_draws_its_name_and_columns_with_types(self):
        svg = draw(SPEC, "light")
        for text in (
            "members",
            "loans",
            "books",
            "due",
            "date",
            "title",
            "text",
            "stars",
            "YOU",
            "LIBRARY",
            "borrows",
            "holds",
        ):
            self.assertIn(text, words(svg))
        self.assertEqual(ET.fromstring(svg).find(f"{NS}title").text, "A library")

    def test_keys_sit_in_the_key_column_of_the_entity_file(self):
        svg = draw(SPEC, "light")
        groups = box_groups(svg, SPEC)
        texts = [
            (e.text, float(e.get("x")), float(e.get("y")))
            for e in ET.fromstring(svg).iter(f"{NS}text")
        ]

        def keys(tid):
            g = groups[tid]
            self.assertEqual(g.get("data-asset"), "entity")
            lft, t, _, b = outline(svg, SPEC, tid)
            parts = subpaths(g.find(f".//{NS}path").get("d"))
            (key_line,) = [p for p in parts if len(p) == 2 and p[0][0] == p[1][0]]
            kx = key_line[0][0]
            found = sorted((y, s) for s, x, y in texts if lft < x < kx and t < y < b)
            return [s for _, s in found]

        self.assertEqual(keys("member"), ["PK"])
        self.assertEqual(keys("loan"), ["PK FK", "PK FK"])
        self.assertEqual(keys("review"), ["FK"])

    def test_each_end_is_its_crows_foot(self):
        svg = draw(SPEC, "light")
        boxes = outlines(svg, SPEC)
        cases = [
            ("member", "loan", "exactly one", "zero or many"),
            ("loan", "book", "one or many", "exactly one"),
            ("member", "card", "exactly one", "zero or one"),
            ("book", "review", "exactly one", "zero or many"),
        ]
        rels = {(r["from"], r["to"]): r for r in SPEC["relations"]}
        for a, b, start, end in cases:
            with self.subTest(relation=f"{a} -> {b}"):
                g = ends_of(svg, SPEC, a, b)
                self.assertEqual(g.get("data-asset"), ENDS[end][0], "the file of the end at 'to'")
                self.assertFalse(dashed(g), "a solid line")
                at_from, at_to = tips(g, boxes, rels[(a, b)])
                self.assertIsNotNone(at_from, "the foot at 'from' reaches its table")
                self.assertIsNotNone(at_to, "the foot at 'to' reaches its table")
                route = points(line_of(g).get("d"))
                level = abs(route[0][1] - route[-1][1]) < 0.5
                self.assertEqual(shape_of(near(heads(g), at_from, at_to), level), ENDS[start][1])
                self.assertEqual(shape_of(near(heads(g), at_to, at_from), level), ENDS[end][1])

    def test_an_end_touches_its_table(self):
        svg = draw(SPEC, "light")
        boxes = outlines(svg, SPEC)
        at_from, at_to = tips(ends_of(svg, SPEC, "member", "loan"), boxes, SPEC["relations"][0])
        self.assertAlmostEqual(at_from[0], boxes["member"][2], places=1)
        self.assertAlmostEqual(at_to[0], boxes["loan"][0], places=1)

    def test_a_relation_to_its_own_table_loops_out_and_back(self):
        loop = {"from": "book", "to": "book", "ends": ["zero or one", "many"], "label": "sequel"}
        found = spec(relations=[loop])
        svg = draw(found, "light")
        boxes = outlines(svg, found)
        g = ends_of(svg, found, "book", "book")
        at_from, at_to = tips(g, boxes, loop)
        t = boxes["book"][1]
        self.assertEqual((at_from[1], at_to[1]), (t, t), "both ends on the top of the table")
        self.assertGreaterEqual(abs(at_to[0] - at_from[0]), 40, "room for an end on each leg")
        route = points(line_of(g).get("d"))
        self.assertLess(min(y for _, y in route), t - 26, "it reaches out past both ends")
        assert_clean(self, svg, found)

    def test_every_table_is_drawn_in_the_accent_of_its_kind(self):
        svg = draw(SPEC, "light")
        for tb in SPEC["tables"]:
            with self.subTest(table=tb["id"]):
                stroke = box_groups(svg, SPEC)[tb["id"]].find(f"{NS}g").get("stroke")
                self.assertEqual(stroke, assets.color_of(look.KINDS[tb.get("kind", "neutral")]))

    def test_light_and_dark_both_draw(self):
        light, dark = draw(SPEC, "light"), draw(SPEC, "dark")
        self.assertNotEqual(light, dark)
        self.assertIn(THEMES["dark"]["page"], dark)

    def test_a_bad_spec_says_what_is_wrong(self):
        tables = SPEC["tables"]
        rel = SPEC["relations"][0]
        cases = [
            (spec(relations=[dict(rel, to="nowhere")]), "nowhere"),
            (spec(relations=[dict(rel, ends=["one", "lots"])]), "zero or many"),
            (spec(relations=[{"from": "member", "to": "loan"}]), "needs 'ends'"),
            (
                spec(
                    tables=[
                        dict(tables[0], columns=[{"name": "id", "key": "primary"}]),
                        *tables[1:],
                    ]
                ),
                "pk",
            ),
            (spec(tables=[dict(tables[0], columns=[]), *tables[1:]]), "columns"),
            (spec(tables=[dict(tables[0], kind="robot"), *tables[1:]]), "kind"),
            (spec(tables=[*tables, dict(tables[0], id="again")]), "share col"),
            (spec(tables=[]), "no tables"),
            (spec(desc=""), "desc"),
        ]
        for bad, says in cases:
            with self.subTest(says=says), self.assertRaises(ValueError) as err:
                draw(bad, "light")
            self.assertIn(says, str(err.exception))

    def test_a_wrong_type_gives_a_plain_error(self):
        tables = SPEC["tables"]
        cases = [
            spec(tables="members"),
            spec(tables=[dict(tables[0], columns="id"), *tables[1:]]),
            spec(tables=[dict(tables[0], columns=[{"name": 1}]), *tables[1:]]),
            spec(tables=[dict(tables[0], row=None), *tables[1:]]),
            spec(relations=[dict(SPEC["relations"][0], ends="one")]),
            spec(relations=[dict(SPEC["relations"][0], shift="up")]),
        ]
        for bad in cases:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                draw(bad, "light")

    def test_no_words_overlap_nothing_is_clipped_and_no_line_crosses_a_table(self):
        for name, found in (("library", SPEC), ("example", json.loads(EXAMPLE.read_text()))):
            for theme in ("light", "dark"):
                svg = draw(found, theme)
                with self.subTest(diagram=name, theme=theme):
                    assert_clean(self, svg, found)
                    self.assertEqual(len(relations(svg, found)), len(found["relations"]))
                    assert_lines_clear(self, svg, found)

    def test_the_store_records_example_draws(self):
        svg = draw(json.loads(EXAMPLE.read_text()), "light")
        for text in ("locks", "pass records", "approvals", "PK", "FK"):
            self.assertIn(text, words(svg))


if __name__ == "__main__":
    unittest.main()
