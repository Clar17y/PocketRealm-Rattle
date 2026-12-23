"""Locate exact disagreements. The native worker gets no saved power values."""
from collections import Counter
from decimal import Decimal, localcontext
from itertools import zip_longest
import json
from struct import pack, unpack
import subprocess

from model import DATA, ROOT, chance, records

MODES = ("pvp", "pve_open_world", "pve_expedition", "pve_boss")


def value(raw):
    return unpack(">d",pack(">Q",raw))[0]


def nearest(base, exponent, precision):
    with localcontext() as ctx:
        ctx.prec = precision
        power = ctx.power(Decimal.from_float(value(base)),Decimal.from_float(value(exponent)))
        return float(power)


def grid_end(threshold):
    """How many nonnegative multiples of 2**-53 are strictly below threshold?"""
    n,d = value(threshold).as_integer_ratio()
    return -(-(n << 53) // d)


def native_inputs():
    path = DATA / "native.in"
    with (DATA / "recorded.in").open("rb") as source, path.open("wb") as dest:
        for line in source:
            parts = line.split(b"\t")
            if len(parts) != 9:
                raise ValueError("Wrong recorded row width")
            # id, mode, scores, ordinary draw and three explicit cutoff probes.
            dest.write(b"\t".join(parts[:5]+parts[6:]))
    return path


def run(binary, inputs, output):
    with inputs.open("rb") as rows, output.open("wb") as actual:
        subprocess.run([binary,"native"],stdin=rows,stdout=actual,check=True)


def analyze(path):
    by_mode = [Counter(rows=0,power=0,chance=0,mixed=0,below=0,equal=0,above=0,
                       grid_pairs=0,grid_rolls=0) for _ in MODES]
    closer = Counter()
    shifts = Counter()
    examples = []
    with path.open("rb") as actual:
        for ref,line in zip_longest(records("recorded"),actual):
            if not ref or not line:
                raise ValueError("Missing native or reference row")
            i,row,expected = ref
            mode,h,a,_,js,*directed = row
            j,*out,power = map(int,line.split())
            c = by_mode[mode]
            c["rows"] += 1
            if j != i or len(out) != 10 or out[:4] != expected[:4] or out[5] != expected[5]:
                raise ValueError(f"Unexpected native preparation or roll at {i}")
            p,q = expected[4],out[4]
            if (q != chance(mode,power) or out[6:] != [int(r < q) for r in [out[5],*directed]]):
                raise ValueError(f"Native finalizer mismatch at {i}")
            if power == js:
                if out != expected:
                    raise ValueError(f"Difference with identical power at {i}")
                continue
            c["power"] += 1
            base,exponent = expected[2:4]
            ref90 = nearest(base,exponent,90)
            if ref90 != nearest(base,exponent,150):
                raise ArithmeticError("Unstable high-precision estimate")
            closer["v8" if ref90 == value(js) else "rattle" if ref90 == value(power) else "neither"] += 1
            shifts[abs(power-js)] += 1
            if p == q:
                continue
            c["chance"] += 1
            for k,old,new in zip(("mixed","below","equal","above"),expected[6:],out[6:],strict=True):
                c[k] += int(old != new)
            start,end = sorted([grid_end(p),grid_end(q)])
            c["grid_pairs"] += int(start != end)
            c["grid_rolls"] += end-start
            examples.append(dict(id=i,mode=MODES[mode],hit=value(h),avoid=value(a),ratio=value(base),
                                 v8_power=value(js),rattle_power=value(power),nearest_estimate=ref90,
                                 v8_chance=value(p),rattle_chance=value(q),steps=q-p,
                                 v8_flags=expected[6:],rattle_flags=out[6:],
                                 grid_start=start,grid_end=end))
    totals = {key:sum(c[key] for c in by_mode) for key in by_mode[0]}
    return dict(modes=dict(zip(MODES,by_mode)),total=totals,
                nearest_at_differing_powers=closer,power_steps=dict(sorted(shifts.items())),
                chance_examples=examples)


if __name__ == "__main__":
    result = analyze(DATA / "accuracy-native.actual")
    print(json.dumps(result,indent=2))
