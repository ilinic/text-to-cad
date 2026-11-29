import unittest
from urllib.parse import unquote, urlsplit

from cad.engine.refs import occurrence_refs, reference_links


class ReferenceLinks(unittest.TestCase):
    def test_same_document_address_and_escaped_fragments(self):
        base = "http://127.0.0.1:3245/6f1c2a4e-1b2c-5d3e-8f4a-0123456789ab?token=example"
        refs = ['inlet/"M3/M4 screw".2', "Upper plate (Ø40)", "spring"]
        rows = reference_links(base, refs)
        self.assertEqual(len(rows), 3)
        for row, ref in zip(rows, refs):
            self.assertEqual(row["ref"], ref)
            self.assertEqual(row["url"].split("#")[0], base)
            self.assertEqual(unquote(urlsplit(row["url"]).fragment), "select=" + ref)
        self.assertTrue(rows[0]["url"].endswith("#select=inlet%2F%22M3%2FM4%20screw%22.2"))
        self.assertTrue(rows[1]["url"].endswith("#select=Upper%20plate%20%28%C3%9840%29"))
        self.assertEqual(reference_links(base + "#old", ["spring"])[0]["url"], base + "#select=spring")

    def test_only_occurrences_not_topology(self):
        structure = {"tree": {"name": "valve", "children": [
            {"name": "ball", "prototype": 0, "instance": 0},
            {"name": "spring", "prototype": 1, "instance": 1},
        ]}}
        self.assertEqual(occurrence_refs(structure), ["valve", "ball", "spring"])
        self.assertIsNone(occurrence_refs(structure, limit=2))
