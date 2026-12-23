"""Rebuild the historical verified-but-wrong rule in a temporary Bazel package."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "measure"))
from mutations import BAZEL

SNAPSHOT = "25a9e3966e220a8b4bab19d4e8efd3c3d3317ac7"
DATA = ROOT / "ordered/boss"


def verify(path, expected):
    if sha256(path.read_bytes()).hexdigest() != expected:
        raise ValueError(f"Unexpected content in {path}")


def reproduce(history):
    evidence = json.loads((ROOT / "boss/results/v1.json").read_text())
    verify(DATA / "round.in", evidence["input_sha256"])
    verify(DATA / "round.expected", evidence["expected_sha256"])
    with TemporaryDirectory(dir=ROOT, prefix="historical_") as tmp:
        folder = Path(tmp)
        target = folder.name
        for path in ("BUILD.bazel", "CONTRACT.md", "specs/Lib.antt", "proofs/Lib.antt",
                     "src/lib.rt", "src/tests.rt", "replay/BUILD.bazel", "replay/proofs/Lib.antt",
                     "replay/src/main.rt"):
            source = subprocess.check_output(["git", "-C", history, "show", f"{SNAPSHOT}:boss/{path}"])
            (folder / path).parent.mkdir(parents=True, exist_ok=True)
            (folder / path).write_bytes(source)
        for path, key in (("CONTRACT.md", "contract"), ("specs/Lib.antt", "spec"),
                          ("src/lib.rt", "kernel"), ("replay/src/main.rt", "adapter")):
            verify(folder / path, evidence[key+"_sha256"])
        # Only the package label changes. Keep the checked dependencies at the experiment revision.
        rule = folder / "replay/BUILD.bazel"
        if rule.read_text().count("//boss:boss") != 1:
            raise ValueError("Missing historical library dependency")
        rule.write_text(rule.read_text().replace("//boss:boss", f"//{target}:boss"))
        subprocess.run([*BAZEL, "test", "--test_output=errors", f"//{target}:boss_test"], cwd=ROOT, check=True)
        subprocess.run([*BAZEL, "build", f"//{target}/replay:replay"], cwd=ROOT, check=True)
        binary = ROOT / "bazel-bin" / target / "replay/replay"
        subprocess.run(["cmp", binary, binary.with_suffix(".verdict")], check=True)
        if binary.with_suffix(".verdict.axioms").exists():
            raise ValueError("Unexpected verdict assumptions")
        actual = folder / "round.actual"
        with (DATA / "round.in").open("rb") as src, actual.open("wb") as out:
            subprocess.run([binary, "round"], stdin=src, stdout=out, check=True)
        verify(actual, evidence["actual_sha256"])
        with (DATA / "round.expected").open("rb") as expected, actual.open("rb") as observed:
            changed = [i for i,(a,b) in enumerate(zip(expected,observed,strict=True),1) if a!=b]
        if len(changed)!=183 or changed[0]!=2817:
            raise ValueError("Unexpected v1 disagreement")
        print(f"Reproduced {len(changed)} mismatches, first at {changed[0]}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--history", type=Path, default=ROOT, help="Git checkout containing the original snapshot")
    reproduce(parser.parse_args().history)
