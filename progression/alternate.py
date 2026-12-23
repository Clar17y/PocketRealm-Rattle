"""Replace only the lookup body and its proof, keeping the public clauses."""
from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parents[1]


def lookup(source):
    start = source.index("\n{\n", source.index("pub fn level_from_xp(")) + 3
    end = source.index("\n}", start)
    body = (ROOT / "progression/binary/lookup.rt").read_text().rstrip()
    return source[:start] + body + source[end:]


def stage(parent, replay=True):
    alt = parent / "binary"
    base = ROOT / "progression"
    for folder in ("src", "specs", "proofs"):
        shutil.copytree(base / folder, alt / folder)
    shutil.copyfile(base / "BUILD.bazel", alt / "BUILD.bazel")
    source = alt / "src/lib.rt"
    source.write_text(lookup(source.read_text()))
    shutil.copyfile(base / "binary/Invariants.antt", alt / "proofs/Invariants.antt")
    relative = alt.relative_to(ROOT)
    if replay:
        shutil.copytree(base / "replay", alt / "replay")
        build = alt / "replay/BUILD.bazel"
        text = build.read_text()
        if text.count("//progression:progression") != 1:
            raise ValueError("Unexpected dependency in the progression replay")
        build.write_text(text.replace("//progression:progression", f"//{relative}:progression"))
    return relative
