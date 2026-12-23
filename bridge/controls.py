"""Check the word codec, bounds, summary indices and an alternative worker."""
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from stage import ROOT,build
from protocol import verify

sys.path.insert(0,str(ROOT / "measure"))
from diagnostics import challenge_logs
from mutations import BAZEL,package,reject

FAULTS = {
    "wrong-byte": ("read16","256 * (b as u32)","255 * (b as u32)"),
    "wrong-half": ("read32","65536 * read16(c, d)","65535 * read16(c, d)"),
    "duplicate-byte": ("encode","digit_byte(value, 65536)","digit_byte(value, 256)"),
    "wrong-magic": ("payload","0x314c5544","0x314c5545"),
    "zero-sequence": ("payload","0 < sequence","0 <= sequence"),
    "reject-maximum": ("payload","count < 129","count < 128"),
    "lost-input": ("payload","1644 * count","1642 * count"),
    "short-minimum": ("minimum","else { 76 }","else { 72 }"),
    "short-maximum": ("maximum","else { 5620 }","else { 5616 }"),
    "reject-full-hp": ("accepted","hp < 101","hp < 100"),
    "reject-singleton": ("accepted","low <= high","low < high"),
    "wrong-draw-bound": ("tape","x < 1000","x < 999"),
    "long-summary": ("words","if mode == 0 {\n        10","if mode == 0 {\n        11"),
    "lost-prefix": ("frame","1 + words","0 + words"),
    "wrong-terminal-index": ("source","3 < i","4 < i"),
}

ALTERNATE = [
    ("read16","(a as u32) + 256 * (b as u32)","(b as u32) * 256 + (a as u32)"),
    ("read32","read16(a, b) + 65536 * read16(c, d)","read16(c, d) * 65536 + read16(a, b)"),
    ("source","if mode == 0 && 3 < i {\n        (full_words(rounds) - 10) + i\n    } else {\n        i",
     "if mode != 0 || i <= 3 {\n        i\n    } else {\n        (full_words(rounds) - 10) + i"),
    ("tape","if x < 1000 { 1 } else { 0 }","if x > 999 { 0 } else { 1 }"),
]


def goals(name):
    fields = {"duplicate-byte":["c","roundtrip"],"lost-prefix":["exact","bounds"]}
    expected = ["returns-clause-"+key for key in fields.get(name,["exact"])]
    return expected,expected


def main():
    with TemporaryDirectory(prefix="proof_controls_",dir=ROOT) as tmp:
        parent = Path(tmp)
        alt = package(parent,"bridge","alternate",ALTERNATE)
        subprocess.run([*BAZEL,"test","--test_output=errors","//bridge:bridge_test",f"//{alt}:bridge_test"],
                       cwd=ROOT,check=True)
        alternate = build(parent,alt)
        result = verify(alternate)
        if result!=verify(ROOT/"ordered/bridge/rattle"):
            raise ValueError("Inconsistent reply streams")
        print("PASS alternative worker and original on both grids and malformed frames")
        for name,edit in FAULTS.items():
            reject(parent,"bridge",name,edit,*goals(name))
        challenge_logs(ROOT / "ordered/bridge/controls",FAULTS,goals)


if __name__=="__main__":
    main()
