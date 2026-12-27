"""Keep the public build and the disposable fault tests in step with their callers."""
import unittest

import controls
from steps import REALM


class Hosting(unittest.TestCase):
    def test_session(self):
        for path in ("base/src/lib.rt", "HOSTING.md"):
            with self.subTest(path=path):
                text = (REALM / "online" / path).read_text(encoding="utf8").lower()
                self.assertIn("transaction pooling", text)
                self.assertIn("time zone", text)

    def test_runtime(self):
        helper = controls.trial_faults()
        self.assertFalse(hasattr(helper, "files"))
        self.assertIn("controls.py runtime", helper.__doc__)
        changes = dict(controls.trial_edits())
        self.assertIn(helper.switch("stop") + " || (sent && workers.finished()", changes["app/src/lib.rt"])
