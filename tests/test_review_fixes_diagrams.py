"""The review's findings on the diagram package, each held by a test."""

import re
import sys
import unittest
from pathlib import Path

from diagram import assets, draw

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "docs" / "diagrams"))


class AssetSafetyTest(unittest.TestCase):
    """Every asset goes into every drawing as it is, so no file may hold anything unsafe."""

    def test_no_asset_holds_a_script_an_event_or_an_outside_file(self):
        files = sorted(assets.FOLDER.glob("*/*.svg"))
        self.assertGreater(len(files), 200)
        for path in files:
            text = path.read_text()
            with self.subTest(asset=f"{path.parent.name}/{path.name}"):
                for bad in ("<script", "<foreignObject", "<image", "<use", "@import", "href="):
                    self.assertNotIn(bad, text)
                self.assertIsNone(re.search(r"\son[a-z]+\s*=", text), "event attribute")
                self.assertIsNone(re.search(r"url\(", text), "a fill or a file by url")
                self.assertNotIn("<defs", text, "the import keeps the drawing only")

    def test_the_index_names_each_file_and_nothing_else(self):
        index = assets.index()["assets"]
        on_disk = {(p.parent.name, p.stem) for p in assets.FOLDER.glob("*/*.svg")}
        listed = {
            (proj, name)
            for name, item in index.items()
            for proj in assets.PROJECTIONS
            if proj in item
        }
        self.assertEqual(on_disk, listed)


class SpecCheckTest(unittest.TestCase):
    def spec(self, **kw):
        base = {
            "title": "t",
            "desc": "d",
            "edges": [],
            "nodes": [{"id": "a", "text": "A", "col": 0, "row": 0}],
        }
        base.update(kw)
        return base

    def node(self, **kw):
        return self.spec(nodes=[{"id": "a", "text": "A", "col": 0, "row": 0, **kw}])

    def test_plain_messages(self):
        cases = [
            (self.spec(nodes=[]), "no nodes"),
            (self.spec(edges=[{"from": "a", "to": "z"}]), "'z', which is not a node"),
            (self.spec(edges=[{"from": "a", "to": "a", "tone": "x)"}]), "tone"),
            (self.node(kind="x"), "kind must be"),
            (self.node(shape="blob"), "blob"),
            (self.node(icon="unicorn"), "unicorn"),
            (self.node(color="green"), "green"),
            (self.node(animation="wobble"), "wobble"),
            (self.spec(edges=[{"from": "a", "to": "a", "end": "arrowish"}]), "end is one of"),
            (
                self.spec(groups=[{"label": "g", "nodes": ["a"], "frame": "frame-x"}]),
                "frame is one of",
            ),
        ]
        for spec, words in cases:
            with self.subTest(words=words), self.assertRaises(ValueError) as err:
                draw(spec, "light")
            self.assertIn(words, str(err.exception))


if __name__ == "__main__":
    unittest.main()
