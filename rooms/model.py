"""Forward shuffle, bounded prefix audit and an independent count of HP changes."""
from collections import Counter
from itertools import product
from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from measure.paired import records
from expedition.model import generator, COMPOSITION, COUNTS

DATA = ROOT / "ordered/rooms"
PREFIX = (18,26,36)
PAD = (1<<32)-1


def all_swaps():
    # Every possible result of floor(draw * (i+1)) is in 0..i. Check the
    # inverse queries against a forward permutation of labeled positions.
    cases = []
    for tier, initial in enumerate(COMPOSITION):
        n = len(initial)
        seen = set()
        for choices in product(*(range(i+1) for i in range(n-1,0,-1))):
            forward = list(range(n))
            for i,j in zip(range(n-1,0,-1), choices, strict=True):
                forward[i],forward[j] = forward[j],forward[i]
            for dest, source in enumerate(forward):
                p = dest
                for i,j in enumerate(reversed(choices),1):
                    p = j if p==i else i if p==j else p
                if p != source:
                    raise ValueError("Inverse query misplaced a label")
            used = len(choices)
            for source in forward:
                kind = initial[source]
                used += COUNTS[tier][kind]-int(kind==2)
            if used != PREFIX[tier]:
                raise ValueError("Tape exhausted or surplus")
            seen.add(tuple(forward))
        cases.append(len(seen))
    return cases


def complete(tier,table,tape):
    if tier>2 or len(tape)<PREFIX[tier]:
        return [0,0]+[PAD]*144
    raw = [0 if x==1<<63 else x for x in tape[:PREFIX[tier]]]
    order,result = generator(tier,raw)
    out = result[:2]
    p = 2
    for kind in order:
        n = result[p+1]
        out.extend(result[p:p+3])
        p += 3
        for code in result[p:p+n]:
            out.extend((code, table[2*code], table[2*code+1]))
        p += n
        out.extend([8,0,0]*(5-n))
    return out+[PAD]*(146-len(out))


def compare():
    for i,(tier,_,*tape),out in records(DATA,"layout"):
        if generator(tier,tape)[1] != out:
            raise ValueError(f"Changed original layout {i}")
    layouts = i
    invalid = extra = 0
    for i,(tier,length,*tail),result in records(DATA,"full"):
        table,tape = tail[:16],tail[16:]
        if length!=len(tape) or complete(tier,table,tape)!=result:
            raise ValueError(f"Wrong frame at {i}")
        invalid += not result[0]
        extra += result[0]>0 and len(tape)>result[1]
    full = i
    themes = []
    for i,(mask,*hp),sums in records(DATA,"orders"):
        if mask!=(i-1)%32768 or len(hp)!=8:
            raise ValueError("Wrong member tape or roster")
        if not mask:
            roster = hp
            hist = [Counter() for _ in range(4)]
            gaps = Counter()
            example = None
        if roster!=hp:
            raise ValueError("Roster changed within a theme")
        # An elite room spans three consecutive bits, starting after a
        # multiple of four trash rolls. The other twelve belong to trash.
        for at in range(4):
            elite = ((mask >> (4*at)) & 7).bit_count()
            trash = mask.bit_count()-elite
            predicted = (12-trash)*hp[0] + trash*hp[1] + (3-elite)*hp[2] + elite*hp[3] + hp[7]
            if predicted != sums[at]:
                raise ValueError(f"Different HP at {i}, room {at}")
            hist[at][predicted] += 1
        gap = max(sums)-min(sums)
        gaps[gap] += 1
        if mask==7:
            example = sums
        if mask==32767:
            if not all(h==hist[0] for h in hist):
                raise ValueError("HP distribution depends on position")
            themes.append(dict(hp=hp,example=example,spread=dict(sorted(gaps.items())),
                               totals=sorted(hist[0].items()),sum_hp=sum(k*v for k,v in hist[0].items())))
    return dict(layout=layouts,full=full,invalid=invalid,long=extra,orders=i,permutations=all_swaps(),
                mismatches=0,themes=themes)


if __name__ == "__main__":
    print(json.dumps(compare(),indent=2))
