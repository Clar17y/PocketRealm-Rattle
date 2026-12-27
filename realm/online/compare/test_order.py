"""Run with python -B -m unittest discover -s realm/online/compare."""
import json
from pathlib import Path
import tempfile
import unittest

import order

SKILLS = ("GET", "player/skills"), ".skills[]"


class MemberOrder(unittest.TestCase):
    def shapes(self, *skills):
        """What one captured answer with these skills shows."""
        row = dict(method="GET", address="/api/v1/player/skills?page=1", status=200, answer={"skills": skills})
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / "knock.json").write_text(json.dumps([row]), encoding="utf-8")
            return order.shapes(Path(folder))

    def test_one_reversed_object_among_right_ones(self):
        right, wrong = {"id": 1, "level": 2, "xp": 3}, {"level": 2, "id": 1}
        original = self.shapes(right)
        self.assertEqual(order.reversed_paths(original, self.shapes(right, {"id": 5, "xp": 6})), set())
        for ours in ([wrong], [right, wrong], [wrong, right]):
            with self.subTest(ours=ours):
                self.assertEqual(order.reversed_paths(original, self.shapes(*ours)), {SKILLS})

    def test_an_order_that_the_original_does_not_keep(self):
        one, other = {"id": 1, "level": 2}, {"level": 2, "id": 1}
        self.assertEqual(order.reversed_paths(self.shapes(one, other), self.shapes(other)), set())


if __name__ == "__main__":
    unittest.main()
