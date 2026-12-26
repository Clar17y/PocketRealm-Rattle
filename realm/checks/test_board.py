"""Offline checks for the numbers that the style sheet lights up for each group of the casino board."""
from pathlib import Path
import re
import unittest

REALM = Path(__file__).resolve().parents[1]
STYLE = (REALM / "style.css").read_text(encoding="utf-8")
BOARD = range(1, 37)
# The page gives each number the class of its color. The other groups go by its position.
GROUPS = {37: ".red", 38: ".black", 39: {n for n in BOARD if n % 2}, 40: {n for n in BOARD if n % 2 == 0},
          41: set(range(1, 13)), 42: set(range(13, 25)), 43: set(range(25, 37)),
          44: set(range(1, 37, 3)), 45: set(range(2, 37, 3)), 46: set(range(3, 37, 3))}


def nth(rule):
    """The numbers that :nth-child(...) picks."""
    a, b = {"odd": (2, 1), "even": (2, 0)}.get(rule) or ((int(m[1] + "1") if m[1] in ("", "-") else int(m[1]), int(m[2] or 0))
                                                         if (m := re.fullmatch(r"(-?\d*)n(\+\d+)?", rule)) else (0, int(rule)))
    return {a*k + b for k in range(37)} & set(BOARD)


def lit(style):
    """For each group the numbers under the pointer and the numbers of a choice without a pointer."""
    under = r'form:has\(\.outside>\[value="(\d+)"\]:hover\) \.inside (\S+) span'
    chosen = r'form:not\(:has\(\.outside>:hover\)\):has\(\.outside>\[value="(\d+)"\]:checked\) \.inside (\S+) span'
    found = []
    for pattern in (under, chosen):
        rules = re.findall(pattern, style)
        sets = {int(place): rule if rule.startswith(".") else set.intersection(*map(nth, re.findall(r":nth-child\(([^)]*)\)", rule))) for place, rule in rules}
        found.append(sets if len(rules) == len(sets) else {})
    return found


class BoardTests(unittest.TestCase):
    def test_each_group_lights_its_own_numbers(self):
        self.assertEqual(lit(STYLE), [GROUPS, GROUPS])

    def test_the_seconds_fit_the_longest_wait(self):
        steps = re.findall(r"animation:second (\d+)s steps\((\d+)\) calc\(var\(--left\) - (\d+)s\) both", STYLE)
        starts = re.findall(r"from \{--second:(\d+)\} to \{--second:0\}", STYLE)
        longest = re.search(r"const NEXT: u32 = ([\d_]+)", (REALM / "app/src/casino_log.rt").read_text(encoding="utf-8"))[1]
        self.assertEqual([*steps, *starts], [("65", "65", "65"), "65"])
        self.assertEqual(int(longest), 65_000)

    def test_a_wrong_rule_is_noticed(self):
        changes = [(f'[value="{a}"]:{state}', f'[value="{b}"]:{state}') for state in ("hover", "checked") for a, b in ((37, 38), (39, 40), (41, 43), (44, 45))]
        changes += [("(odd)", "(even)"), ("(-n+12)", "(-n+13)"), ("(n+13)", "(n+12)"), ("(-n+24)", "(-n+23)"), ("(n+25)", "(n+26)"),
                    ("(3n+1)", "(3n+2)"), ("(3n)", "(2n)"), (".inside .red", ".inside .black"), (".inside", ".outside")]
        for old, new in changes:
            with self.subTest(old=old):
                self.assertIn(old, STYLE)
                self.assertNotEqual(lit(STYLE.replace(old, new)), [GROUPS, GROUPS])


if __name__ == "__main__":
    unittest.main()
