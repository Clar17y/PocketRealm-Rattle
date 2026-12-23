"""Rebuild a historical checked package and reproduce its recorded failed replay."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from mutations import BAZEL, BUILD_WITH_VERDICT, ROOT


def verify(path, expected):
    if sha256(path.read_bytes()).hexdigest() != expected:
        raise ValueError(f"Unexpected content in {path}")


def reproduce(history, snapshot, crate, grid, differences, first):
    data = ROOT / "ordered" / crate
    evidence = json.loads((ROOT / crate / "results/v1.json").read_text())
    verify(data / f"{grid}.in", evidence["input_sha256"])
    verify(data / f"{grid}.expected", evidence["expected_sha256"])
    with TemporaryDirectory(dir=ROOT, prefix="proof_controls_history_") as tmp:
        folder = Path(tmp)
        target = folder.name
        for path in ("BUILD.bazel", "CONTRACT.md", "specs/Lib.antt", "proofs/Lib.antt",
                     "src/lib.rt", "src/tests.rt", "replay/BUILD.bazel", "replay/proofs/Lib.antt",
                     "replay/src/main.rt"):
            source = subprocess.check_output(["git", "--no-replace-objects", "-C", history, "show", f"{snapshot}:{crate}/{path}"])
            (folder / path).parent.mkdir(parents=True, exist_ok=True)
            (folder / path).write_bytes(source)
        for path, key in (("CONTRACT.md", "contract"), ("specs/Lib.antt", "spec"),
                          ("src/lib.rt", "kernel"), ("replay/src/main.rt", "adapter")):
            verify(folder / path, evidence[key+"_sha256"])
        # Only the package label changes. Keep the checked dependencies at the experiment revision.
        rule = folder / "replay/BUILD.bazel"
        label = f"//{crate}:{crate}"
        definition = rule.read_text()
        if definition.count(label) != 1:
            raise ValueError("Missing historical library dependency")
        rule.write_text(definition.replace(label, f"//{target}:{crate}"))
        subprocess.run([*BAZEL, "test", "--test_output=errors", f"//{target}:{crate}_test"], cwd=ROOT, check=True)
        subprocess.run([*BUILD_WITH_VERDICT, f"//{target}/replay:replay"], cwd=ROOT, check=True)
        binary = ROOT / "bazel-bin" / target / "replay/replay"
        subprocess.run(["cmp", binary, binary.with_suffix(".verdict")], check=True)
        if binary.with_suffix(".verdict.axioms").exists():
            raise ValueError("Unexpected verdict assumptions")
        actual = folder / f"{grid}.actual"
        with (data / f"{grid}.in").open("rb") as src, actual.open("wb") as out:
            subprocess.run([binary, grid], stdin=src, stdout=out, check=True)
        verify(actual, evidence["actual_sha256"])
        with (data / f"{grid}.expected").open("rb") as expected, actual.open("rb") as observed:
            changed = [i for i,(a,b) in enumerate(zip(expected,observed,strict=True),1) if a!=b]
        if len(changed)!=differences or changed[0]!=first:
            raise ValueError("Unexpected v1 disagreement")
        print(f"Reproduced {len(changed)} mismatches, first at {changed[0]}")
