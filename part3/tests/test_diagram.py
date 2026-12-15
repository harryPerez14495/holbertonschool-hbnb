"""Compare the documented ER model with a fresh Task 9 SQLite schema."""
import re
import sqlite3
import unittest
from pathlib import Path
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
SOURCE = (ROOT / "docs/hbnb-er.mmd").read_text(encoding="utf8")


class DiagramTests(unittest.TestCase):
    def setUp(self):
        self.conn = sqlite3.connect(":memory:")
        self.addCleanup(self.conn.close)
        self.conn.executescript((ROOT / "sql/schema.sql").read_text(encoding="utf8"))
        self.tables = {name for name, in self.conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'")}
        self.entities = {}
        for table, body in re.findall(r"(?m)^    (\w+) \{([^}]+)\}", SOURCE):
            fields = {}
            for line in body.strip().splitlines():
                kind, name, *keys = line.split('"')[0].split()
                fields[name] = (kind, set("".join(keys).split(",")) - {""})
            self.entities[table] = fields

    def test_table_names_columns_and_types(self):
        self.assertEqual(set(self.entities), self.tables)
        for table in self.tables:
            actual = {r[1]: r[2] for r in self.conn.execute(f"PRAGMA table_info({table})")}
            self.assertEqual({k: v[0] for k, v in self.entities[table].items()}, actual)

    def test_keys(self):
        for table in self.tables:
            keys = {r[1]: ({"PK"} if r[5] else set()) for r in
                    self.conn.execute(f"PRAGMA table_info({table})")}
            for fk in self.conn.execute(f"PRAGMA foreign_key_list({table})"):
                keys[fk[3]].add("FK")
            for index in self.conn.execute(f"PRAGMA index_list({table})"):
                if index[3] == "u":
                    cols = list(self.conn.execute(f"PRAGMA index_info({index[1]})"))
                    if len(cols) == 1:
                        keys[cols[0][2]].add("UK")
            self.assertEqual({k: v[1] for k, v in self.entities[table].items()}, keys)

    def test_cardinalities(self):
        expected = []
        for table in self.tables:
            fields = {r[1]: r for r in self.conn.execute(f"PRAGMA table_info({table})")}
            for fk in self.conn.execute(f"PRAGMA foreign_key_list({table})"):
                child = fields[fk[3]]
                self.assertTrue(child[3])
                expected.append((fk[2], "||--o{" if child[5] else "||..o{", table))
                self.assertIn(f'{fk[3]} FK "{fk[2]}.{fk[4]}"' if not child[5]
                              else f'{fk[3]} PK, FK "{fk[2]}.{fk[4]}"', SOURCE)
        actual = re.findall(r"(?m)^    (\w+) (\S+) (\w+) : ", SOURCE)
        self.assertCountEqual(actual, expected)

    def test_readme(self):
        readme = (ROOT / "README.md").read_text(encoding="utf8")
        self.assertIn("```mermaid\n" + SOURCE + "```", readme)
        self.assertIn("(docs/hbnb-er.svg)", readme)
        self.assertIn("(docs/hbnb-er.mmd)", readme)

    def test_export(self):
        root = ElementTree.parse(ROOT / "docs/hbnb-er.svg").getroot()
        self.assertTrue(root.tag.endswith("}svg"))
        for table, fields in self.entities.items():
            node = next(n for n in root.iter() if n.get("id", "").startswith(
                "entity-" + table + "-"))
            labels = set(node.itertext())
            self.assertTrue(({table} | set(fields)) <= labels)
