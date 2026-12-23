"""Stream complete, sequential input and answer pairs for numerical replays."""
from itertools import zip_longest


def records(folder, name):
    with (folder / f"{name}.in").open("rb") as src, (folder / f"{name}.expected").open("rb") as out:
        for i,(a,b) in enumerate(zip_longest(src,out),1):
            if not a or not b:
                raise ValueError(f"Bad {name} length")
            j,*row = map(int,a.split())
            k,*answer = map(int,b.split())
            if i != j or i != k:
                raise ValueError(f"Bad {name} row ID at {i}")
            yield i,row,answer
