"""Publish what the scenarios found. Every FILE holds the lines that the laboratory printed for one pair, or for a part of it.

    python -B -m online.together.results COMMIT PROGRAM original-rattle=FILE[,FILE] [rattle-original=FILE] [...]

Writes results/plays.json and the table in README.md.
"""
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PLAYS = HERE / "results/plays.json"
PAGE = HERE / "README.md"
MARKS = "<!-- plays -->\n", "<!-- end of plays -->\n"
NAMES = {"original-original": "Two originals", "original-rattle": "Original, then Rattle server",
         "rattle-original": "Rattle server, then original", "rattle-rattle": "Two Rattle servers"}


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read(files):
    checks = {}
    for file in files.split(","):
        for line in Path(file).read_text(encoding="utf8").splitlines():
            if line.startswith('{"scenario"'):
                found = json.loads(line)
                checks.setdefault(found["scenario"], []).append({"check": found["check"], "good": found["good"]})
    return checks


def table(plays):
    pairs = [pair for pair in NAMES if pair in plays["pairs"]]
    rows = ["| Scenario | " + " | ".join(NAMES[pair] for pair in pairs) + " |", "| --- |" + " --- |" * len(pairs)]
    for scenario in dict.fromkeys(name for pair in pairs for name in plays["pairs"][pair]):
        found = [[c["good"] for c in plays["pairs"][pair].get(scenario, [])] for pair in pairs]
        rows.append(f"| `{scenario}` | " + " | ".join(f"{sum(f)} of {len(f)}" if f else "not played" for f in found) + " |")
    failed = [f"- {NAMES[pair]}, `{scenario}`: {c['check']}" for pair in pairs
              for scenario, checks in plays["pairs"][pair].items() for c in checks if not c["good"]]
    return "\n".join(rows + ["", "Checks that failed:", "", *(failed or ["- none"])]) + "\n"


def filled(page, plays):
    before, rest = page.split(MARKS[0])
    return before + MARKS[0] + table(plays) + MARKS[1] + rest.split(MARKS[1])[1]


def main(commit, program, *pairs):
    plays = {"commit": commit, "program": digest(program),
             "pairs": {name: read(files) for name, files in (pair.split("=", 1) for pair in pairs)}}
    if not set(plays["pairs"]) <= set(NAMES) or not all(plays["pairs"].values()):
        raise ValueError("an unknown pair or an empty file")
    PLAYS.parent.mkdir(exist_ok=True)
    PLAYS.write_text(json.dumps(plays, indent=1, ensure_ascii=False) + "\n", encoding="utf8", newline="\n")
    PAGE.write_text(filled(PAGE.read_text(encoding="utf8"), plays), encoding="utf8", newline="\n")


if __name__ == "__main__":
    main(*sys.argv[1:])
