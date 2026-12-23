"""Check signed elapsed time with Euclidean division and exact binary inputs."""
from fractions import Fraction
import json
from pathlib import Path
from struct import pack,unpack
import sys

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "ordered/accrual"
sys.path.insert(0, str(ROOT/"measure"))
from paired import records


def number(raw):
    return unpack(">d",pack(">Q",raw))[0]


def scaled(rate):
    # Round once to the IEEE product, then apply the positive half tie.
    product = Fraction(float(Fraction(rate)*100))
    return int(product+Fraction(1,2))


def compare():
    sizes = {}
    truncated = half_changes = scale_changes = 0
    examples = {}
    for i,(backward,elapsed,carry,raw),out in records(DATA,"time"):
        ticks = (-elapsed if backward else elapsed)//1000
        multiplier = scaled(number(raw))
        credit,remain = divmod(carry+ticks*multiplier,100)
        if out != [max(0,credit),max(0,-credit),remain]:
            raise ValueError(f"Time mismatch at {i}")
        alternative = divmod(carry+(-1 if backward else 1)*(elapsed//1000)*multiplier,100)
        truncated += int(alternative != (credit,remain))
        sizes["time"] = i
    for i,(raw,),out in records(DATA,"rate"):
        x = number(raw)
        correct = scaled(x)
        if out != [correct]:
            raise ValueError(f"Scaling mismatch at {i}")
        naive = int(x*100+0.5)
        exact = int(Fraction(x)*100 + Fraction(1,2))
        if naive != correct:
            half_changes += 1
            examples.setdefault("add_half",dict(id=i,rate=x,game=correct,other=naive))
        if exact != correct:
            scale_changes += 1
            examples.setdefault("unrounded_product",dict(id=i,rate=x,game=correct,other=exact))
        sizes["rate"] = i
    for i,row,out in records(DATA,"valid"):
        x,low,high = (Fraction(number(raw)) for raw in row)
        if out != [int(x.denominator==1 and low<=x<=high)]:
            raise ValueError(f"Validation mismatch at {i}")
        sizes["valid"] = i
    if sizes != dict(time=200000,rate=300000,valid=100000):
        raise ValueError("Wrong grid lengths")
    return dict(counts=sizes,mismatches=0,truncating_elapsed=truncated,adding_half=half_changes,
                exact_product=scale_changes,examples=examples)


if __name__ == "__main__":
    print(json.dumps(compare(),indent=2))
