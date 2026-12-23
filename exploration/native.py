"""Compare integer-exponent previews. Native requests have no power column."""
from collections import Counter
from filecmp import cmp
from fractions import Fraction
from itertools import zip_longest
import json
import subprocess

from model import DATA, ROOT, bits, complement, records, value


def compare(packages):
    source = DATA / "native.in"
    with (DATA / "curve.in").open("rb") as rows, source.open("wb") as dest:
        for line in rows:
            dest.write(line.rsplit(b"\t",1)[0]+b"\n")
    outputs = []
    for pkg in packages:
        output = DATA / f"{pkg.name}-native.actual"
        with source.open("rb") as rows, output.open("wb") as out:
            subprocess.run([ROOT / "bazel-bin" / pkg / "replay/replay","native"],
                           stdin=rows,stdout=out,check=True)
        outputs.append(output)
    if len(outputs) != 2 or not cmp(*outputs,shallow=False):
        raise ValueError("Native Rattle variants disagree")
    return analyze(outputs[0])


def analyze(path):
    counts = Counter(rows=0,powered=0,powers_differ=0,probabilities_differ=0)
    nearest = Counter(v8=0,rattle=0,neither=0)
    samples = {}
    channels = Counter()
    names = ["ambush","site","resource","cache","exit"]
    with path.open("rb") as actual:
        for original,line in zip_longest(records(DATA,"curve"),actual):
            if not original or not line:
                raise ValueError("Native curve length")
            i,(n,rate,js),expected = original
            j,kind,base,exponent,p,observed = map(int,line.split())
            if j != i or expected[:3] != [kind,base,exponent]:
                raise ValueError(f"Native curve preparation at {i}")
            if kind != 2 and observed:
                raise ValueError("Unexpected power outside the ordinary branch")
            if p != bits(complement(value(observed)) if kind == 2 else kind):
                raise ValueError(f"Native curve subtraction at {i}")
            counts["rows"] += 1
            counts["powered"] += int(kind == 2)
            if js == observed:
                if expected[3] != p:
                    raise ValueError("Different outputs with identical power")
                continue
            counts["powers_differ"] += 1
            exact = Fraction.from_float(value(base))**n
            rounded = bits(float(exact))
            nearest["v8" if rounded == js else "rattle" if rounded == observed else "neither"] += 1
            changed = expected[3] != p
            if changed:
                counts["probabilities_differ"] += 1
                channels[names[(i-1)%5] if i<=200000 else "extra"] += 1
            key = "changed" if changed else "absorbed"
            samples.setdefault(key,dict(id=i,turns=n,rate=value(rate),base=value(base),v8_power=value(js),
                rattle_power=value(observed),nearest=value(rounded),v8=value(expected[3]),rattle=value(p)))
    return dict(counts=counts,nearest=nearest,changed_channels=channels,samples=samples)


def save(packages):
    data = compare(packages)
    (DATA / "native.json").write_text(json.dumps(data,indent=2)+"\n")
    print("Native comparison",dict(data["counts"]))
