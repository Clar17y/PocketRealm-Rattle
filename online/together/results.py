"""Publish what the scenarios found. Every FILE holds the lines that the laboratory printed for one pair, or for a part of it.

    python -B -m online.together.results COMMIT PROGRAM LATER original-rattle=FILE[,FILE] [later-rattle=FILE] [...]

LATER is the commit of every `later`. Writes results/plays.json and the table in README.md.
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
         "rattle-original": "Rattle server, then original", "rattle-rattle": "Two Rattle servers",
         "later-later": "Two later TypeScript servers", "later-rattle": "Later TypeScript server, then Rattle server",
         "rattle-later": "Rattle server, then later TypeScript server"}


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read(pair, files, later):
    checks = {}
    for file in files.split(","):
        scenes, completed, final = {}, None, None
        for line in Path(file).read_text(encoding="utf8").splitlines():
            if not line.startswith(('{"scenario"', '{"completed"', '{"pair"')):
                continue
            found = json.loads(line)
            if final is not None:
                raise ValueError(f"{file}: extra results after the final record")
            if "pair" in found:
                final = found
            elif completed is not None:
                raise ValueError(f"{file}: extra results after the scenes ended")
            elif "completed" in found:
                completed = found["completed"]
            else:
                name = found["scenario"]
                if type(found["good"]) is not bool:
                    raise ValueError(f"{file}: invalid check")
                scenes.setdefault(name, []).append({"check": found["check"], "good": found["good"]})
        failed = any(not c["good"] for group in scenes.values() for c in group)
        if (not scenes or checks.keys() & scenes.keys() or completed != [[name, len(group)] for name, group in scenes.items()]
                or final != {"pair": pair, "later": later if "later" in pair else None, "requested": list(scenes),
                             "running": {"a": True, "b": True}, "exit": int(failed)}):
            raise ValueError(f"{file}: incomplete or inconsistent run for {pair}")
        checks.update(scenes)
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


def main(commit, program, later, *pairs):
    plays = {"commit": commit, "program": digest(program), "later": later,
             "pairs": {name: read(name, files, later) for name, files in (pair.split("=", 1) for pair in pairs)}}
    if not set(plays["pairs"]) <= set(NAMES) or not all(plays["pairs"].values()):
        raise ValueError("an unknown pair or an empty file")
    PLAYS.parent.mkdir(exist_ok=True)
    PLAYS.write_text(json.dumps(plays, indent=1, ensure_ascii=False) + "\n", encoding="utf8", newline="\n")
    PAGE.write_text(filled(PAGE.read_text(encoding="utf8"), plays), encoding="utf8", newline="\n")


if __name__ == "__main__":
    main(*sys.argv[1:])
