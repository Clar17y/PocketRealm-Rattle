"""Run from the root with the lab request script as the first argument.

Use a quiet checkout. Each fault gets its own build. A final clean build is
needed before reusing the lab binaries. Only the named detector counts.
"""
import argparse
import json
from pathlib import Path
import re
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
ONLINE = HERE.parents[1]
DESK: Path


def request(helper, *args):
    number = 1 + max((int(p.stem[4:]) for p in DESK.glob("ask-*.txt") if p.stem[4:].isdigit()), default=0)
    cmd = [sys.executable, str(helper)]
    subprocess.run([*cmd, *args], stdout=subprocess.DEVNULL, check=True)
    answer = DESK / f"answer-{number}.txt"
    if not answer.exists():
        subprocess.run([*cmd, "wait", str(number), "900"], stdout=subprocess.DEVNULL, check=True)
    text = answer.read_text(encoding="utf8")
    if (DESK / f"ask-{number}.txt").read_text().strip() != " ".join(args):
        raise ValueError("another request used this number")
    full = DESK / f"full-{number}.txt"
    return number, "EXIT 0 after" in text, full.read_text(encoding="utf8", errors="replace") if full.exists() else text


def detected(case, log):
    if case.get("proof"):
        fn, clause = case["name"].split(".")
        errors = re.findall(r"^error: (.+)$", log, re.M)
        goals = re.findall(r"^\s+goal ([^,\n]+),", log, re.M)
        return ("error executing RattleTheorem" in log and errors
                and all(re.match(r"^.([\w-]+-)?" + fn + r". has goals", error) for error in errors)
                and any(g.startswith("returns") and g.endswith("-clause-" + clause) for g in goals))
    if "test" in case:
        return re.search(r"^FAILED\s+[\w:]*::" + re.escape(case["test"]) + r": panicked", log, re.M)
    if "unexpected" in case:
        # An unauthorized request stops the lab before it can compare the remaining steps.
        lines = log.splitlines()
        return (case["step"] + " [" in lines
                and "Error: Unexpected game request " + case["unexpected"] in lines)
    return re.search(r"^" + re.escape(case["suite"]) + r" step \d+ .*differs at ", log, re.M)


def change(case):
    path = ONLINE / case["file"]
    if not path.resolve().is_relative_to(ONLINE) or path.suffix != ".rt":
        raise ValueError(case["file"])
    original = path.read_bytes()
    old, new = case["old"].encode(), case["new"].encode()
    if original.count(old) != 1 or old == new:
        raise ValueError("stale fault " + case["name"])
    return path, original, original.replace(old, new)


def run(helper, case):
    path, original, changed = change(case)
    proof = case.get("proof")
    package = case["file"].split("/src/")[0]
    targets = [f"//realm/online/{package}/..."]
    if "suite" in case:
        # The scripted clients can catch the same fault before its named replay runs.
        targets = ["//realm/online/bot:botstandstill", "//realm/online/bot:onlinebot_test"]
    elif case.get("scenario"):
        targets = ["//realm/online/bot:botscenarios_test"]
    elif "test" in case:
        crate = {"bot": "onlinebot", "bot/gate": "botgate", "bot/cards": "botcards", "bot/rules": "botrules"}[package]
        targets = [f"//realm/online/{package}:{crate}_test"]
    try:
        path.write_bytes(changed)
        build, ok, log = request(helper, "proved" if proof else "quick", *targets)
        numbers = [build]
        if "suite" in case:
            if not ok:
                return numbers, False
            replay, ok, log = request(helper, "bot", case["suite"])
            numbers.append(replay)
        return numbers, bool(not ok and detected(case, log))
    finally:
        if path.read_bytes() != changed:
            raise RuntimeError(f"concurrent change in {path}, inspect before restoring")
        path.write_bytes(original)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    global DESK
    parser.add_argument("helper", type=Path)
    parser.add_argument("desk", type=Path, help="lab request directory")
    parser.add_argument("names", nargs="*", help="fault names or proof or runtime")
    parser.add_argument("--minutes", type=int, help="stop starting new faults after this many minutes")
    parser.add_argument("--check", action="store_true", help="check edits without building")
    args = parser.parse_args()
    DESK = args.desk
    cases = json.loads((HERE / "faults.json").read_text(encoding="utf8"))
    names = {case["name"] for case in cases}
    if len(names) != len(cases) or set(args.names) - names - {"proof", "runtime"}:
        parser.error("duplicate or unknown fault")
    expected = set()
    for package in ("bot/cards", "bot/rules", "bot/gate/pure", "https/pure"):
        for path in (ONLINE / package / "src").rglob("*.rt"):
            source = path.read_text(encoding="utf8")
            for match in re.finditer(r"^\s*(?:ensures|requires) (\w+) \{", source, re.M):
                function = re.findall(r"\bfn (\w+)\(", source[:match.start()])[-1]
                expected.add((path.relative_to(ONLINE).as_posix(), function + "." + match[1]))
    covered = {(c["file"], c["name"]) for c in cases if c.get("proof")}
    if expected != covered:
        parser.error(f"unmatched clauses {sorted(expected ^ covered)}")
    for case in cases:
        change(case)
    if args.check:
        print(len(cases), "unique edits")
        return
    start = time.monotonic()
    failed = []
    for case in cases:
        name = case["name"]
        kind = "proof" if case.get("proof") else "runtime"
        if args.names and name not in args.names and kind not in args.names:
            continue
        if args.minutes is not None and time.monotonic() - start >= args.minutes * 60:
            raise SystemExit("time limit, resume with " + name)
        numbers, found = run(args.helper, case)
        detector = case.get("test") or case.get("suite") or "proof " + name
        result = f"{name} {numbers} " + ("found by " if found else "NOT confirmed by ") + detector
        with (DESK / "faults.log").open("a", encoding="utf8") as file:
            print(result, file=file)
        print(result, flush=True)
        if not found:
            failed.append(name)
    if failed:
        raise SystemExit("unconfirmed: " + ", ".join(failed))


if __name__ == "__main__":
    main()
