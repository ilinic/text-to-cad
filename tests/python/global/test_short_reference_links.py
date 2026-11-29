import tempfile
import unittest
from unittest.mock import patch

from cad.engine.refs import occurrence_refs
from cad_server.engine.registry import Folder
from cad_server.engine.short_links import issue, lookup, target


class ShortReferenceLinks(unittest.TestCase):
    def test_persistent_alias_and_escaping(self):
        ident = "6f1c2a4e-1b2c-5d3e-8f4a-0123456789ab"
        ref = 'inlet/"M3/M4 screw".2'
        with tempfile.TemporaryDirectory() as directory:
            folder = Folder(directory)
            alias = issue(folder, ident, ref)
            self.assertEqual(len(alias), 8)
            self.assertEqual(issue(Folder(directory), ident, ref), alias)
            self.assertEqual(lookup(Folder(directory), alias), (ident, ref))
            self.assertEqual(target(folder, alias), f"/{ident}#select=inlet%2F%22M3%2FM4%20screw%22.2")
            self.assertNotEqual(issue(folder, ident, "spring"), alias)
            self.assertIsNone(lookup(folder, "../secret"))
            with self.assertRaises(ValueError):
                issue(folder, ident, "ball,spring")

    def test_collision_extends_without_reusing_an_alias(self):
        ident = "6f1c2a4e-1b2c-5d3e-8f4a-0123456789ab"
        with tempfile.TemporaryDirectory() as directory:
            folder = Folder(directory)
            with patch("cad_server.engine.short_links.hashlib.sha256") as digest:
                digest.return_value.digest.return_value = b"a" * 32
                first = issue(folder, ident, "ball")
                second = issue(folder, ident, "spring")
            self.assertEqual(len(first), 8)
            self.assertEqual(len(second), 9)
            self.assertEqual(lookup(folder, first), (ident, "ball"))
            self.assertEqual(lookup(folder, second), (ident, "spring"))

    def test_only_occurrences_not_topology(self):
        structure = {"tree": {"name": "valve", "children": [
            {"name": "ball", "prototype": 0, "instance": 0},
            {"name": "spring", "prototype": 1, "instance": 1},
        ]}}
        self.assertEqual(occurrence_refs(structure), ["valve", "ball", "spring"])
        self.assertIsNone(occurrence_refs(structure, limit=2))
