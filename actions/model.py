"""Independent action table and ordered resource-cost checks using integer fractions."""
from itertools import zip_longest
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "ordered/actions"
sys.path.insert(0, str(ROOT))
from measure.ieee import add, bits, decode, minimum, mul, rounded


def flags(row):
    kind, current, cap, limit, n, *values = row
    if len(values) != n:
        raise ValueError("Bad effect count")
    here = [x for x in values if x & 1]
    named = any(x & 2 for x in here)
    buff = any(x & 6 == 6 for x in here)
    negative = any(x & 152 == 8 for x in here)
    magic = any(x & 384 == 384 for x in here)
    pinned = any(x & 96 == 96 for x in here)
    num, den = mul(rounded(current, cap), (100,1)) if cap else (0,1)
    conditions = (False, num < limit*den, num > limit*den, buff, named, not buff,
                  not named, negative or magic, magic)
    return list(map(int, (named,buff,negative,magic,pinned,conditions[kind])))


def choose(row):
    turn, length, test, met, pin, present, stamina, mana, *defs = row

    def reason(kind, s, m):
        if not kind:
            return 4
        short = int(stamina < s) + 2*int(mana < m)
        return 0 if (short == 1 and kind == 2) else short

    errors = [reason(*defs[:3]),reason(*defs[3:])]
    intended = int(bool(test and met and present))
    failure = 0 if pin else errors[intended]
    actual = 2 if pin or failure else intended
    alternate = 2-intended if test and present and actual != 2 and not errors[1-intended] else 0
    return [(turn-1)%length, intended, actual, pin, int(failure > 0), failure, alternate]


def pair(row):
    a, b, da, db = row

    def side(attacker, defender, reduction):
        offensive, magic = attacker & 1, attacker & 2
        blocked = defender & 8 if magic else offensive and defender & 4
        bonus = (3,2) if offensive and defender & 16 else (1,1)
        return [int(bool(blocked)), bits(bonus), reduction]

    return side(a,b,db)+side(b,a,da)


def cost(row):
    current, cap, debit, regen, defined, exhausted, paid, turn = row
    charged = int(defined and not exhausted and not paid)
    n, d = minimum((cap,1), add((current-charged*debit,1), decode(regen)))
    raw = bits((abs(n), d)) | (int(n < 0) << 63)
    return [charged,raw,turn+1]


def compare():
    coverage, examples = {}, {}
    named_positive = crossed = neg = suppressed = 0
    for name, fn in (("condition",flags),("choose",choose),("pair",pair),("cost",cost)):
        with (DATA / f"{name}.in").open("rb") as f, (DATA / f"{name}.expected").open("rb") as g:
            for i,(a,b) in enumerate(zip_longest(f,g),1):
                if not a or not b:
                    raise ValueError("Mismatched grid lengths")
                j,*row = map(int,a.split())
                k,*observed = map(int,b.split())
                expected = fn(row)
                if j != i or k != i or expected != observed:
                    raise ValueError(f"{name} {i} {row[:16]}: expected {expected}, got {observed}")
                coverage[name] = i
                if name == "condition":
                    kind, current, cap, threshold = row[:4]
                    if kind == 4 and expected[1] and not any(expected[2:4]):
                        named_positive += 1
                    if kind in (1,2) and cap:
                        exact = current*100 < cap*threshold if kind == 1 else current*100 > cap*threshold
                        if exact != expected[-1]:
                            crossed += 1
                            examples.setdefault("ratio", dict(row=i, actual=expected[-1], exact=int(exact)))
                elif name == "choose":
                    if expected[4] and row[2] and row[5]:
                        other = row.copy()
                        other[3] = 1-row[3]
                        suppressed += choose(other)[2] != 2
                elif name == "cost":
                    neg += expected[1] >> 63
    return dict(coverage=coverage, mismatches=0, positive_named=named_positive, crossed=crossed,
                suppressed=suppressed, negative=neg, examples=examples)


if __name__ == "__main__":
    print(json.dumps(compare(), indent=2))
