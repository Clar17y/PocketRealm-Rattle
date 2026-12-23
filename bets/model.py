"""Check the game result with a grammar, exact rational inputs and enumerated layouts."""
from fractions import Fraction
import json
from pathlib import Path
import re
from struct import pack, unpack
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "measure"))
from paired import records

DATA = ROOT / "ordered/bets"
BLANK = "\t\v\f \n\r\u00a0\u1680\u2028\u2029\u202f\u205f\u3000\ufeff"
BLANK += "".join(chr(k) for k in range(0x2000,0x200b))
DECIMAL = re.compile(r"([+-]?)([0-9]*)(?:\.([0-9]*))?(?:[eE]([+-]?[0-9]+))?")
BASES = {"0x": (16,r"[0-9a-fA-F]+"), "0o": (8,r"[0-7]+"), "0b": (2,r"[01]+")}
SPLITS = {(0,x) for x in (1,2,3)}
SPLITS.update((n,n+1) for n in range(1,37) if n%3)
SPLITS.update((n,n+3) for n in range(1,34))
CORNERS = {(n,n+1,n+3,n+4) for n in range(1,33) if n%3}


def number(text):
    text = text.strip(BLANK)
    if not text:
        return 0
    if text in ("Infinity","+Infinity","-Infinity"):
        return 37
    prefix = text[:2].lower()
    if prefix in BASES:
        base,pattern = BASES[prefix]
        return min(37,int(text[2:],base)) if re.fullmatch(pattern,text[2:]) else 38
    matched = DECIMAL.fullmatch(text)
    if not matched:
        return 38
    sign,whole,frac,exponent = matched.groups(default="")
    if not whole+frac:
        return 38
    n = int(whole+frac) * (-1 if sign=="-" else 1)
    if n==0:
        return 0
    power = int(exponent or "0")-len(frac)
    if power < -400:
        return 0
    if power > 2:
        return 37
    value = float(Fraction(n,1) * Fraction(10)**power)
    return int(value) if value.is_integer() and 0<=value<=36 else 37


def validate(kind,raw,text):
    amount = unpack(">d",pack(">Q",raw))[0]
    if not amount.is_integer() or amount<1:
        return 1
    if amount>1000:
        return 2
    if kind==0:
        match = re.match(r"[+-]?[0-9]+",text.lstrip(BLANK))
        return 0 if match and 0<=int(match[0])<=36 else 3
    if kind in (1,8):
        fields = tuple(sorted(number(x) for x in text.split(",")))
        if len(fields)!=(2 if kind==1 else 4) or 38 in fields:
            return 4 if kind==1 else 8
        if kind==1:
            return 0 if fields in SPLITS else 5
        return 0 if fields in CORNERS else 9
    if kind in (2,3,4,5):
        return 0
    if kind==6:
        return 0 if text in ("1-12","13-24","25-36") else 6
    if kind==7:
        return 0 if text in ("col1","col2","col3") else 7
    return 10


def check():
    # The model compares exact decimal ratios, independently of the kernel's
    # remainder test. Check the two constants used to bound tiny values.
    cutoff = 10**355 // 2**1075
    if cutoff != 24703282292062327208828439643411 or not (10**323 < 2**1075 and 10**356//2**1075>=10**32):
        raise ValueError("Unexpected zero-rounding boundary")
    counts = [[0]*39,[0]*11]
    seen_units = set()
    good_splits, good_corners = set(), set()
    for which,name in enumerate(("token","value")):
        for i,fields,result in records(DATA,name):
            n,*units = fields[2:] if which else fields
            if n!=len(units) or n>32 or any(x>65535 or x<0 for x in units):
                raise ValueError(f"Invalid UTF-16 fields at {name} {i}")
            text = "".join(map(chr,units))
            if which:
                kind,raw = fields[:2]
                code = validate(kind,raw,text)
                if not code and kind in (1,8):
                    values = tuple(number(s) for s in text.split(","))
                    (good_splits if kind==1 else good_corners).add(values)
            else:
                code = number(text)
                if n==1:
                    seen_units.add(units[0])
            if result != [code]:
                raise ValueError(f"{name} {i} differs: {ascii(text)} expected {result}, model {code}")
            counts[which][code] += 1
    if len(seen_units)!=65536 or len(good_splits)!=2*len(SPLITS) or len(good_corners)!=24*len(CORNERS):
        raise ValueError("Incomplete code-unit or layout coverage")
    return dict(classes=counts[0], reasons=counts[1], units=len(seen_units), split_orders=len(good_splits),
                corner_orders=len(good_corners), tiny_floor=str(cutoff), mismatches=0)


if __name__=="__main__":
    print(json.dumps(check(),indent=2))
