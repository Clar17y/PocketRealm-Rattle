"""Offline checks for the research index."""
from contextlib import redirect_stderr
from io import StringIO
import re
import unittest
from unittest.mock import patch

import index


class IndexTests(unittest.TestCase):
    def test_snapshot(self):
        page = index.render().decode()
        self.assertEqual(re.findall(r"/pull/(\d+)\)", page), list(map(str, range(42, 0, -1))))
        shas = re.findall(r"/blob/([0-9a-f]{40})/", page)
        self.assertEqual(len(shas), 126)
        self.assertEqual(len(set(shas)), 42)
        self.assertEqual(shas[:3], [index.BASE] * 3)
        for offset in range(0, 126, 3):
            self.assertEqual(len(set(shas[offset:offset + 3])), 1)

    def test_unsafe_revision_never_reaches_git(self):
        with patch.object(index, "git") as git, patch.object(index, "BASE", "--all"):
            with self.assertRaisesRegex(ValueError, "commit ID"):
                index.render()
            git.assert_not_called()

    def test_wrong_snapshot(self):
        with patch.object(index, "BASE", "45da9c32bd3ff19221f3066a1830176b2aa2162c"):
            with self.assertRaisesRegex(ValueError, "42 merges"):
                index.render()

    def test_wrong_area_even_when_present_at_merge(self):
        studies = index.STUDIES[:-1] + (index.STUDIES[-2],)
        with patch.object(index, "STUDIES", studies):
            with self.assertRaisesRegex(ValueError, "PR #42.*bets/README"):
                index.render()

    def test_missing_sample(self):
        studies = index.STUDIES[:-1] + (("rooms", "Rooms", index.REPORT, ("Data", "absent.json")),)
        with patch.object(index, "STUDIES", studies):
            with self.assertRaisesRegex(ValueError, "PR #42.*absent.json"):
                index.render()

    def test_incomplete_history_prevents_write(self):
        with patch.object(index, "git", return_value=""), patch.object(index, "PAGE") as page:
            self.check_failure(["--write"], "local Git history")
            page.write_bytes.assert_not_called()

    def test_stale_markdown(self):
        with patch.object(index, "render", return_value=b"page\n"), patch.object(index, "PAGE") as page:
            page.read_bytes.return_value = b"page\n\n"
            self.check_failure([], "Stale reports/README.md")
            page.write_bytes.assert_not_called()

    def check_failure(self, args, message):
        with patch("sys.argv", ["index.py", *args]), redirect_stderr(StringIO()) as errors:
            with self.assertRaises(SystemExit) as failure:
                index.main()
        self.assertEqual(failure.exception.code, 1)
        self.assertIn(message, errors.getvalue())


if __name__ == "__main__":
    unittest.main()
