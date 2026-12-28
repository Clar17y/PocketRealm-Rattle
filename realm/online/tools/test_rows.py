"""Run with python -B -m unittest discover -s realm/online/tools."""
import unittest

import rows


class Generator(unittest.TestCase):
    def test_checked_in_bytes(self):
        manifest = rows.MANIFEST.read_text(encoding="utf8")
        first = rows.render(manifest)
        self.assertEqual(first, rows.render(manifest))
        for path, text in first.items():
            self.assertEqual(path.read_bytes(), text.encode(), path.name)

    def test_outside(self):
        manifest = rows.MANIFEST.read_text(encoding="utf8")
        tables, _ = rows.parse(manifest)
        self.assertEqual(len(tables), 87)
        files = rows.render(manifest)
        outside = files[rows.ROOT / "outside/src/lib.rt"]
        self.assertEqual(outside.count("table!("), 10)
        for table in tables:
            if table.model in rows.OUTSIDE:
                self.assertIn(f"pub mod {table.name} ", outside)
                self.assertNotIn(f"&{table.name}::TABLE,", files[rows.ROOT / "src/generated.rt"])
                self.assertNotIn(f"rows::{table.name}::", files[rows.TRIAL])

    def test_sort_keys_keep_native_types(self):
        tables, _ = rows.parse(rows.MANIFEST.read_text(encoding="utf8"))
        for table in tables:
            names = {c.name for c in table.columns}
            for c in table.columns:
                if c.kind in ("DateTime", "Decimal"):
                    self.assertNotIn(rows.projection(c).split(" AS ")[-1], names)

    def test_manifest(self):
        tables, enums = rows.parse(rows.MANIFEST.read_text(encoding="utf8"))
        tables = [t for t in tables if t.model not in rows.OUTSIDE]
        self.assertEqual(len(tables), 77)
        self.assertEqual(sum(len(t.columns) for t in tables), 730)
        self.assertEqual(set(enums), {"ConditionType", "ResourceType"})
        for t in tables:
            fields = {c.name for c in t.columns}
            self.assertEqual(len(fields), len(t.columns))
            self.assertTrue(set(t.key) <= fields)
            for key in t.unique:
                self.assertTrue(set(key.split("+")) <= fields)

    def test_unmapped_key_is_an_error(self):
        manifest = rows.MANIFEST.read_text(encoding="utf8")
        with self.assertRaises(ValueError):
            rows.render(manifest.replace("Account accounts id", "Account accounts missing", 1))

    def test_unknown_type_is_an_error(self):
        manifest = rows.MANIFEST.read_text(encoding="utf8")
        with self.assertRaises(ValueError):
            rows.render(manifest.replace("id String uuid()", "id Unknown uuid()", 1))


if __name__ == "__main__":
    unittest.main()
