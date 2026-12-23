"""Compose the existing integer-fraction models, independently of the game and native workers."""
from functools import lru_cache
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from bonuses.model import CLIP,eligible,value
from measure.ieee import ONE,ZERO,add,bits,decode,minimum,mul,rounded
from measure.paired import records
from rolls.model import VALUES,clamp

DATA = ROOT / "ordered/craft"


class Draws:
    def __init__(self,mask,supplied,tape):
        self.mask,self.supplied,self.tape = mask,supplied,tape
        self.offset = 0

    def take(self,position):
        if self.mask>>position & 1:
            word = self.supplied[position]
            return ZERO if word>>63 else minimum(CLIP,decode(word))
        raw = self.tape[self.offset]
        self.offset += 1
        return decode(raw)


def item(row):
    kind,slot = row[:2]
    bases = [0,*row[2:11],0,0,row[11]]
    pool = eligible(kind,slot,bases)
    code = sum(key << (4*i) for i,key in enumerate(pool))
    return bases,pool,code


def pick(bases,pool,draws,index):
    a,b = mul(draws.take(index),(len(pool),1))
    key = pool[a//b]
    return key,value(key,bases[key],draws.take(index+1))


def awards(data,rank,draws):
    bases,pool,code = data
    n = rank if pool else 0
    pairs = [0]*8
    totals = [ZERO]*12
    for i in range(n):
        key,amount = pick(bases,pool,draws,2*i)
        pairs[2*i:2*i+2] = key,bits(amount)
        totals[key-1] = add(totals[key-1],amount)
    return [code,n,draws.offset,*pairs,*map(bits,totals)]


@lru_cache(maxsize=8192)
def chances(delta,luck,factor):
    result = []
    for base,per_level,per_luck,low,high in VALUES[1:]:
        v = add(add(base,mul((delta,1),per_level)),mul((luck,1),per_luck))
        result.append(clamp(mul(clamp(v,low,high),factor),low,high))
    return result


def tier(x,cutoffs):
    a,b = x
    for i,(c,d) in enumerate(cutoffs):
        if a*d>=b*c:
            return i
    return 3


def critical(data,skill,need,luck,factor,draws):
    bases,pool,code = data
    rates = chances(skill-need,luck,factor)
    rank = tier(draws.take(0),rates) if pool else 0
    k,v = pick(bases,pool,draws,1) if rank else (0,ZERO)
    return [code,bits(factor),*map(bits,rates),rank,int(rank>0),k,bits(v),draws.offset]


def compare():
    mixed_masks = both_multipliers = mask_changes = multiplier_changes = 0
    for i,row,expected in records(DATA,"bonus"):
        rank,mask = row[12:14]
        data = item(row)
        result = awards(data,rank,Draws(mask,row[14:22],row[22:]))
        if result!=expected:
            raise ValueError(f"Bonus mismatch {i}")
        # An incorrect implementation that treats every partial tape as absent.
        if mask not in (0,255):
            mixed_masks += 1
            altered = awards(data,rank,Draws(0,[],row[22:]))
            mask_changes += int(result[11:]!=altered[11:])

    for j,row,expected in records(DATA,"crit"):
        skill,need,luck,ip,v,op,w,mask = row[12:20]
        raw = w if op else v if ip else bits(ONE)
        factor = decode(raw) if bits(ONE)<raw<0x7ff0000000000000 else ONE
        data = item(row)
        result = critical(data,skill,need,luck,factor,Draws(mask,row[20:23],row[23:]))
        if result!=expected:
            raise ValueError(f"Crit mismatch {j}")
        if ip and op:
            both_multipliers += 1
            other = decode(v) if bits(ONE)<v<0x7ff0000000000000 else ONE
            changed = critical(data,skill,need,luck,other,Draws(mask,row[20:23],row[23:]))
            multiplier_changes += int(changed[5]!=result[5])

    prior = None
    continuations = charged = changed_tiers = different_stats = consumed_window = 0
    first = None
    # First two calls are linked. Then 390 singletons. Remaining groups have up to four rows.
    for k,row,expected in records(DATA,"chain"):
        data = item(row)
        skill,need,luck,champion = row[12:16]
        factor = rounded(10+champion,10)
        t = row[16:]
        a = critical(data,skill,need,luck,factor,Draws(0,[],t))
        rank = a[5]
        b = awards(data,rank,Draws(0,[],t[a[9]:]))
        result = [rank,a[6],*a[2:5],*a[7:10],a[9]+b[2],b[1],*b[11:]]
        if result!=expected:
            raise ValueError(f"Service projection mismatch {k}")
        if rank:
            earlier = awards(data,rank,Draws(0,[],t[1:]))
            different_stats += int(earlier[11:]!=b[11:])
        if k==2 or (k>392 and (k-393)%4):
            continuations += 1
            previous,cost,was_critical = prior
            consumed_window += int(cost==9)
            if previous[:16]!=row[:16] or previous[16+cost:]!=t[:9-cost]:
                raise ValueError(f"Broken tape continuation {k}")
            if was_critical:
                charged += 1
                wrong_roll = previous[16+cost-2]
                other = tier(decode(wrong_roll),chances(skill-need,luck,factor))
                if other!=rank:
                    changed_tiers += 1
                    if first is None:
                        first = dict(id=k,original=rank,changed=other,original_draw=t[0],changed_draw=wrong_roll)
        prior = row,result[8],bool(rank)
    if (i,j,k,continuations)!=(65536,50003,100000,74707):
        raise ValueError("Unexpected fixture coverage")
    return dict(awards=i,criticals=j,chains=k,mismatches=0,
                mixed_masks=mixed_masks,partial_masks_change_totals=mask_changes,
                both_multipliers=both_multipliers,after_epic=consumed_window,
                input_over_option_changes_tiers=multiplier_changes,continuations=continuations,
                earlier_totals_differ=different_stats,after_crit=charged,next_tiers_differ=changed_tiers,
                first=first)


if __name__=="__main__":
    print(json.dumps(compare(),indent=2))
