"""Compare the complete party after ordered healing and isolate three rule changes."""
from fractions import Fraction
from pathlib import Path
from struct import unpack,pack
import sys
import json

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "ordered/support"
sys.path.insert(0,str(ROOT / "measure"))
from paired import records


def apply(group,variant="original"):
    hp = [r[0] for r in group]
    alive = {i for i,h in enumerate(hp) if h>0}
    results = []
    for i,(_,cap,category,kind,manual,flat,fraction_bits,entry,prior) in enumerate(group):
        change = target = 0
        if i in alive and category and kind in (1,2):
            t = i
            if kind == 2:
                if manual-1 in alive:
                    t = manual-1
                else:
                    def rank(j):
                        if variant=="snapshot":
                            return group[j][0],j
                        if variant=="relative":
                            return Fraction(hp[j],group[j][1]),j
                        return hp[j],j
                    t = min(alive-{i},key=rank,default=i)
                target = t+1
            fraction = unpack(">d",pack(">Q",fraction_bits))[0]
            scale = group[t][1] if variant=="target" else cap
            requested = flat+int(float(Fraction(fraction)*scale))
            after = min(group[t][1],hp[t]+requested)
            change = after-hp[t]
            hp[t] = after
        half = prior+entry*change
        results.append((target,max(change,0),max(-change,0),max(0,half),max(0,-half)))
    return [len(group),*(x for i,row in enumerate(results) for x in (hp[i],*row))]


def compare():
    total = changes = 0
    variants = {k:0 for k in ("snapshot","relative","target")}
    examples = {}
    for i,(n,*raw),out in records(DATA,"group"):
        if len(raw) != 9*n:
            raise ValueError(f"Participant count at {i}")
        group = [raw[j:j+9] for j in range(0,len(raw),9)]
        expected = apply(group)
        if out != expected:
            raise ValueError(f"Party mismatch at {i}")
        total += n
        for mode in variants:
            altered = apply(group,mode)
            if altered != expected:
                variants[mode] += 1
                examples.setdefault(mode,i)
        changes += sum(g>0 or d>0 for g,d in zip(out[3::6],out[4::6],strict=True))
    if (i,total) != (30000,147096):
        raise ValueError("Unexpected replay size")
    return dict(rows=i,participants=total,mismatches=0,heals_with_change=changes,
                different_groups=variants,first=examples)


if __name__ == "__main__":
    print(json.dumps(compare(),indent=2))
