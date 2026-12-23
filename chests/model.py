"""Integer-only check of ordered chest probabilities and conditional grants."""
from functools import lru_cache
from itertools import zip_longest
from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "ordered/chests"
sys.path.insert(0, str(ROOT))
from measure.ieee import ONE, ZERO, add, bits, decode, minimum, mul, rounded

LOW, HIGH = (1, 2, 3, 5), (2, 4, 6, 9)
RECIPE = [rounded(n, 1000) for n in (4, 15, 40, 60)]
ADVANCED = [rounded(n, 100) for n in (1, 3, 8, 12)]


def ceil(x):
    return (x[0]+x[1]-1) // x[1]


def index(count, draw):
    n, d = mul((count, 1), draw)
    return n // d


def tier(rooms):
    return min(3, max(0, rooms-1))


def amount(k, raw):
    draw = ZERO if raw >> 63 else minimum(ONE, decode(raw))
    return LOW[k] + index(HIGH[k] - LOW[k] + 1, draw)


def lookup(size, rooms, draw, recipe):
    k = tier(rooms)
    return [size, min(2, size+1), LOW[size], HIGH[size], bits(RECIPE[size]), amount(size, draw),
            int(recipe < bits(RECIPE[size])), k, LOW[k], HIGH[k], bits(RECIPE[k]),
            bits(ADVANCED[k]), amount(k, draw)]


@lru_cache(maxsize=4096)
def factors(rooms, bonus, elites, bosses):
    part = rounded(bonus, rooms) if rooms else ZERO
    auto = add(ONE, mul(part, (1, 2)))
    role = add(mul((elites, 1), rounded(1, 5)), mul((bosses, 1), (1, 2)))
    return auto, add(auto, role)


def rewards(rooms, bonus, elites, bosses, sig, eligible, count, known, material, recipe, advanced, pick):
    k = tier(rooms)
    rolls = amount(k, material)
    auto, factor = factors(rooms, bonus, elites, bosses)
    base = ceil(mul((rolls, 1), auto))
    reported = ceil(mul((rolls, 1), factor))
    extra = eligible * max(0, reported - base)
    signature = sig * (1 + elites + 2*bosses)
    p, q = bits(mul(RECIPE[k], auto)), bits(mul(ADVANCED[k], auto))
    passed = int(recipe < p)
    unlocked = int(passed and count > known)
    trace = 12
    if unlocked:
        grant = 1
        selected = known + 1 + index(count-known, decode(pick))
        trace = 10*trace+3
    else:
        trace = 10*trace+4
        if count > 0 and advanced < q:
            grant = 2
            selected = 1 + index(count, decode(pick))
            trace = 10*trace+5
        else:
            grant = selected = 0
    if grant and not 1 <= selected <= count:
        raise ValueError("Bad special selection")
    return [k, rolls, bits(auto), base, reported, extra, signature, p, q, passed, unlocked, grant, selected, trace]


def compare():
    coverage, traces = {}, {123: 0, 124: 0, 1245: 0}
    promoted = all_known = no_candidates = once = gaps = 0
    examples = {}
    witnesses = {}

    def witness(fault, expected, wrong):
        if fault not in witnesses and expected != wrong:
            witnesses[fault] = dict(grid=name, row=i, expected=expected, changed=wrong)

    for name, calculate in (("lookup", lookup), ("rewards", rewards)):
        with (DATA / f"{name}.in").open("rb") as inputs, (DATA / f"{name}.expected").open("rb") as answers:
            for i, (row, answer) in enumerate(zip_longest(inputs, answers), 1):
                if not row or not answer:
                    raise ValueError(f"Missing {name} record")
                j, *request = map(int, row.split())
                k, *output = map(int, answer.split())
                expected = calculate(*request)
                if i != j or i != k or output != expected:
                    raise ValueError(f"{name} {i}: {request}, {output} expected {expected}")
                coverage[name] = i
                if name == "lookup":
                    once += output[-1] > HIGH[output[7]]
                    size, rooms, raw, recipe = request
                    witness("cap-rare", output[7], min(2, output[7]))
                    witness("inclusive-recipe", output[6], int(recipe <= output[4]))
                    if "exclude-high" not in witnesses:
                        draw = ZERO if raw >> 63 else minimum(ONE, decode(raw))
                        wrong = LOW[size] + index(HIGH[size] - LOW[size], draw)
                        witness("exclude-high", output[5], wrong)
                    continue
                rooms, bonus, elites, bosses, sig, eligible, count, known, *draws = request
                _, rolls, _, base, reported, extra, _, _, _, passed, unlocked, grant, selected, trace = output
                if rooms > 0:
                    witness("all-bonus", output[2], bits((3,2)))
                factor = decode(output[2])
                x, y = mul((rolls, 1), factor)
                witness("floor-attempts", base, x//y)
                if sig:
                    witness("one-signature", output[6], 1 + elites + bosses)
                if not eligible:
                    witness("ignore-pool", extra, max(0, reported-base))
                if passed:
                    witness("unlock-known", unlocked, 1)
                if not unlocked and count and draws[2] == output[8]:
                    witness("advanced-tie", grant, 2)
                if unlocked:
                    witness("forget-prefix", selected, selected-known)
                    witness("extra-draw", trace, 1234)
                traces[trace] += 1
                all_known += grant == 2 and passed and count == known
                gaps += reported > base + extra
                no_candidates += passed and count == 0
                # What if the two multipliers were combined as exact fractions?
                d = 10*max(1, rooms)
                n = d + 5*bonus + max(1, rooms)*(2*elites + 5*bosses)
                exact = (rolls*n + d-1) // d
                if exact != reported:
                    promoted += 1
                    examples.setdefault("ceiling", dict(row=i, inputs=request[:8], rolls=rolls,
                                                        reported=reported, exact=exact))
    if coverage != dict(lookup=100000, rewards=120000) or len(witnesses) != 11:
        raise ValueError("Incomplete chest sample")
    return dict(coverage=coverage, mismatches=0, above_range=once, reported_gap=gaps,
                all_known_advanced=all_known, passed_without_candidates=no_candidates,
                exact_material_changes=promoted, traces=traces, examples=examples, witnesses=witnesses)


if __name__ == "__main__":
    print(json.dumps(compare(), indent=2))
