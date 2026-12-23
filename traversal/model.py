"""Follow the variable-length tape using ordered, independently enabled comparisons."""
from collections import Counter
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from exploration.model import rates,replay,value
from measure.paired import records

DATA = ROOT / "ordered/traversal"


def walk(n,tape,exit_chance,enabled):
    masks = []
    cursor = 0
    x,e = enabled
    for _ in range(n):
        draws = tape[cursor:cursor+4]
        if len(draws)!=4:
            raise ValueError("Exhausted ordinary draws")
        mask = sum(weight for draw,threshold,weight in zip(draws,(0.005,0.0015,0.0005,0.0002),
                                                           (1,2,4,8),strict=True) if draw<threshold)
        cursor += 4
        if x:
            if tape[cursor]<exit_chance:
                x = 0
                mask += 16
            cursor += 1
        if e:
            if tape[cursor]<0.0001:
                e = 0
                mask += 32
            cursor += 1
        masks.append(mask)
    return cursor,x,e,masks


def compare():
    turns = used = ambushes = distance = 0
    for i,row,answer in records(DATA,"tours"):
        n = row[0]
        chances,_ = rates(row[:8])
        chances.append(0.0001)
        tape = list(map(value,row[8:]))
        if replay(n,chances,tape)!=answer or len(tape)!=6*n:
            raise ValueError(f"Earlier simulation {i}")
        turns += n
        used += answer[0]
    for j,row,answer in records(DATA,"travel"):
        if answer!=[row[0],*(int(value(v)<0.04) for v in row[1:])] or len(row)!=1+row[0]:
            raise ValueError(f"Travel mismatch at {j}")
        ambushes += sum(answer[1:])
        distance += row[0]

    changes = Counter()
    split_turns = 0
    for k,row,answer in records(DATA,"split"):
        n,cut,word = row[:3]
        p = value(word)
        tape = list(map(value,row[3:]))
        flags = int(p>0),1
        left,x,e,prefix = walk(cut,tape,p,flags)
        right,rx,re,suffix = walk(n-cut,tape[left:],p,(x,e))
        new,nx,ne,restarted = walk(n-cut,tape[left:],p,flags)
        complete = [left+right,rx,re,*prefix,*suffix]
        if complete!=replay(n,[0.005,0.0015,0.0005,0.0002,p,0.0001],tape):
            raise ValueError(f"Continuation mismatch at {k}")
        if answer!=[left,x,e,*complete[:3],left+new,nx,ne,*prefix,*suffix,*prefix,*restarted]:
            raise ValueError(f"Game mismatch at {k}")
        # Model self-check for the uninterrupted tape. padding.py challenges
        # the compiled worker separately, preserving both prefixes in split mode.
        changed_tape = tape[:left+right]+[0.0]*(len(tape)-left-right)
        if walk(n,changed_tape,p,flags)!=(left+right,rx,re,prefix+suffix):
            raise ValueError(f"Padding affected result {k}")
        split_turns += n
        changes["masks"] += int(restarted!=suffix)
        changes["cursor"] += int(new!=right)
        changes["hidden"] += int(restarted==suffix and new!=right)
        changes["flags"] += int((nx,ne)!=(rx,re))
        changes["extra"] += new-right
    if (i,j,k)!=(4096,1024,2363):
        raise ValueError("Incorrect sample sizes")
    return dict(tours=i,turns=turns,draws=used,travel=j,travel_turns=distance,ambushes=ambushes,
                split=k,split_turns=split_turns,mismatches=0,changes=dict(changes))


if __name__=="__main__":
    print(json.dumps(compare(),indent=2))
