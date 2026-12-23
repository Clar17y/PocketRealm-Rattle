"""Regression cases for selecting the intended numerical function."""
import unittest
from mutations import edit_body

SOURCE = """//! Call `pub fn complete(n: u32)` for the full result.
fn previous(n: u32) -> u32
{
    n + 1
}
pub fn complete(n: u32) -> u32
    ensures { result ≡ n + 1 }
{
    n + 1
}
"""


class Selection(unittest.TestCase):
    def test_only_the_requested_body_changes(self):
        changed = edit_body(SOURCE, "complete", "n + 1", "n + 2")
        self.assertEqual(changed, SOURCE.removesuffix("1\n}\n") + "2\n}\n")
        self.assertEqual(edit_body(SOURCE, "previous", "n + 1", "n"), SOURCE.replace("n + 1", "n", 1))

    def test_missing_or_ambiguous_declaration(self):
        for text in (SOURCE.split("\npub fn")[0], SOURCE + SOURCE):
            with self.assertRaisesRegex(ValueError, "one declaration"):
                edit_body(text, "complete", "n + 1", "n")

    def test_missing_body_cannot_select_the_next_function(self):
        with self.assertRaises(ValueError):
            edit_body(SOURCE.replace("\n{\n", " {\n", 1), "previous", "n + 1", "n")

    def test_noop_or_ambiguous_change(self):
        with self.assertRaises(ValueError):
            edit_body(SOURCE, "complete", "n + 1", "n + 1")
        with self.assertRaises(ValueError):
            edit_body(SOURCE.replace("n + 1", "(n + 1) + (n + 1)"), "complete", "n + 1", "n")


if __name__ == "__main__":
    unittest.main()
