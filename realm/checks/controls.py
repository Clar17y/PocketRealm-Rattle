"""Check the native revision decision against five specific mistakes."""
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "measure"))
from diagnostics import challenge_logs
from mutations import BAZEL, confirm, package

FAULTS = {
    "accept-old": ("advance", "actual != submitted", "actual < submitted"),
    "reuse": ("advance", "(0, actual + 1)", "(0, actual)"),
    "wrong-eligibility": ("advance", "allowed != 1", "allowed == 1"),
    "early-limit": ("advance", "actual == u32::MAX", "actual >= u32::MAX - 1"),
    "stale-overwrite": ("advance", "(1, actual)", "(1, submitted)"),
}
ALTERNATE = ("advance", "actual != submitted", "submitted != actual")


def goals(name):
    fields = {
        "accept-old": ["status", "revision", "authorized"],
        "reuse": ["revision", "authorized", "consumed"],
        "wrong-eligibility": ["status", "revision", "authorized"],
        "early-limit": ["status", "revision"],
        "stale-overwrite": ["revision", "unchanged"],
    }
    expected = ["returns-clause-" + field for field in fields[name]]
    witnessed = name in ("reuse", "stale-overwrite")
    return expected, expected if witnessed else []


def main():
    folder = ROOT / "ordered/realm/controls"
    folder.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="proof_controls_", dir=ROOT) as tmp:
        parent = Path(tmp)
        alt = package(parent, "realm/gate", "alternate", [ALTERNATE])
        subprocess.run([*BAZEL, "test", "--test_output=errors", f"//{alt}:revision_test"],
                       cwd=ROOT, check=True)
        for name, edit in FAULTS.items():
            path = package(parent, "realm/gate", name, [edit])
            result = subprocess.run([*BAZEL, "build", f"//{path}:revision"], cwd=ROOT,
                                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            if result.returncode != 1:
                raise ValueError(f"Expected theorem rejection for {name}, got exit {result.returncode}")
            confirm(result.stdout.decode(), edit[0], *goals(name))
            (folder / f"{name}.log").write_bytes(result.stdout)
            print(f"PASS {name}")
        challenge_logs(folder, FAULTS, goals)


if __name__ == "__main__":
    main()
