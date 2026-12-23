"""Require the exact gate and field theorem failures in isolated packages."""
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


FIELD_FAULTS = {
    "bill-return": ("route", "{ 0 } else { 50 }", "{ 50 } else { 50 }"),
    "extra-turn": ("route", "else { 50 }", "else { 51 }"),
    "old-location": ("route", "(fare, destination, current)", "(fare, current, current)"),
    "lost-return": ("route", "(fare, destination, current)", "(fare, destination, destination)"),
    "charge-decay-twice": ("capacity", "target.saturating_sub(node.decayed)", "target"),
    "no-decay": ("capacity", "node.remaining.saturating_sub(loss)", "node.remaining"),
}
FIELD_ALTERNATE = ("route", "destination == previous", "previous == destination")


def field_goals(name):
    names = {"bill-return": ["price", "free"], "extra-turn": ["price", "outward", "other"],
             "old-location": ["arrival"], "lost-return": ["return_point"]}
    expected = ["returns-clause-" + key for key in names.get(name, ["exact"])]
    return expected, expected


def verify(source, target, faults, alternate, expected):
    folder = ROOT / "ordered/realm/controls" / target
    folder.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="proof_controls_", dir=ROOT) as tmp:
        parent = Path(tmp)
        alt = package(parent, source, "alternate", [alternate])
        subprocess.run([*BAZEL, "test", "--test_output=errors", f"//{alt}:{target}_test"],
                       cwd=ROOT, check=True)
        for name, edit in faults.items():
            path = package(parent, source, name, [edit])
            result = subprocess.run([*BAZEL, "build", f"//{path}:{target}"], cwd=ROOT,
                                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            if result.returncode != 1:
                raise ValueError(f"Expected theorem rejection for {name}, got exit {result.returncode}")
            confirm(result.stdout.decode(), edit[0], *expected(name))
            (folder / f"{name}.log").write_bytes(result.stdout)
            print(f"PASS {name}")
        challenge_logs(folder, faults, expected)


if __name__ == "__main__":
    verify("realm/gate", "revision", FAULTS, ALTERNATE, goals)
    verify("realm/field", "field", FIELD_FAULTS, FIELD_ALTERNATE, field_goals)
