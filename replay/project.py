"""Project the pinned LF grid onto the pure spend interface. No gameplay code here."""
import hashlib
from itertools import zip_longest
from pathlib import Path
import sys

DIGESTS = {
    "inputs.tsv": "a96fdf891b3c2bfc21e93cef87016928b610e6e1a4cebeeea95a20a941cd0f7e",
    "expected.tsv": "dd69749a585d516a21a5bfd1d4be1bc6b03c5e1bed20a01aa067193daffec3fd",
}


def project(folder):
    for name, digest in DIGESTS.items():
        with (folder / name).open("rb") as source:
            if hashlib.file_digest(source, "sha256").hexdigest() != digest:
                raise ValueError(f"Unexpected reference bytes in {name}")
    count = 0
    with (
        (folder / "inputs.tsv").open("rb") as inputs,
        (folder / "expected.tsv").open("rb") as expected,
        (folder / "spend.in").open("wb") as cases,
        (folder / "spend.expected").open("wb") as answers,
    ):
        for count, (row, wanted) in enumerate(zip(inputs, expected, strict=True), 1):
            row_id, _, _, _, _, _, cost = row.rstrip(b"\n").split(b"\t")
            other_id, balance, _, _, after = wanted.rstrip(b"\n").split(b"\t")
            if row_id != other_id or int(row_id) != count or int(cost) <= 0:
                raise ValueError(f"Invalid pair on row {count}")
            cases.write(b"\t".join((row_id, balance, cost)) + b"\n")
            answers.write(row_id + b"\t" + after + b"\n")
    if count != 1_000_000:
        raise ValueError(f"Unexpected row count {count}")
    print(f"Prepared {count} spend cases using displayed balances and positive costs.")


def report_difference(folder):
    with (
        (folder / "spend.in").open("rb") as cases,
        (folder / "spend.expected").open("rb") as answers,
        (folder / "spend.actual").open("rb") as results,
    ):
        for n, (case, expected, actual) in enumerate(zip_longest(cases, answers, results), 1):
            if expected != actual:
                raise SystemExit(f"spendTurns v1 row {n}, input {case!r}, TS {expected!r}, Rattle {actual!r}")
    raise SystemExit("No differing row found. Check cmp and file availability.")


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] not in ("prepare", "diff"):
        raise SystemExit("Usage: project.py prepare|diff DATA_DIR")
    action = project if sys.argv[1] == "prepare" else report_difference
    action(Path(sys.argv[2]))
