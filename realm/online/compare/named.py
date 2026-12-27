"""Check full replay logs against a closed list of exact differences."""

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import sys


SUMMARY = re.compile(r"([\w-]+) (\d+) steps, (\d+) differences? in (\d+) cases?")
FIELD = re.compile(r"/(?:responses|rows|messages|late)(?:/(?:[^/~*?\[\]{}]|~[01])+)+")
DEFAULT = Path(__file__).with_name("named.json")


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key {key!r}")
        result[key] = value
    return result


def decode(text):
    return json.loads(text, object_pairs_hook=unique)


def compact(value):
    """Keep small values readable and compare large structures without copying response bodies."""
    if isinstance(value, (list, dict)) and value != {"$absent": True}:
        encoded = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
        return {"sha256": hashlib.sha256(encoded).hexdigest()}
    return value


def observation(row):
    field = {key: row[key] for key in ("table", "primaryKey") if key in row}
    for key in ("expected", "actual"):
        if key not in row:
            raise ValueError(f"missing {key}")
        value = row[key]
        if (key == "actual" and row["expected"] == {"$absent": True}
                and re.fullmatch(r"/[^/]+/(?:late/)?rows/\d+", row["path"]) and "table" not in row):
            # An additional insert has no recorded ID to bind. Keep the full row apart from its fresh UUID.
            if not isinstance(value, dict) or not value.get("table") or not isinstance(value.get("after"), dict):
                raise ValueError("missing extra row")
            after = value["after"]
            if value.get("before") is None and re.fullmatch(
                    r"[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}", str(after.get("id"))):
                value = dict(value, after=dict(after, id={"generated": "uuid4"}))
            field["insert"] = value["table"]
        field[key] = compact(value)
    return field


def signature(suite, step, field):
    """An exact relative JSON pointer plus both values and the identity of a changed row."""
    if not isinstance(field, dict) or not isinstance(field.get("path"), str):
        raise ValueError("missing field path")
    path = field["path"]
    if not FIELD.fullmatch(path):
        raise ValueError(f"expected a literal replay field at {suite}/{step}{path}")
    keys = {"path", "expected", "actual"}
    if path.startswith(("/rows/", "/late/rows/")):
        # A newly inserted extra row has no recording key. Match its entire payload instead.
        if (re.fullmatch(r"/(?:late/)?rows/\d+", path) and field.get("expected") == {"$absent": True}
                and isinstance(field.get("insert"), str) and field["insert"]):
            keys.add("insert")
        else:
            keys.update(("table", "primaryKey"))
            if not isinstance(field.get("table"), str) or not field["table"]:
                raise ValueError(f"missing table at {suite}/{step}{path}")
            if not isinstance(field.get("primaryKey"), dict) or not field["primaryKey"]:
                raise ValueError(f"missing row identity at {suite}/{step}{path}")
    if field.keys() != keys:
        raise ValueError(f"incorrect field keys at {suite}/{step}{path}")
    # Canonical JSON preserves the difference between true and 1.
    return suite, step, path, json.dumps(field, sort_keys=True, separators=(",", ":"), allow_nan=False)


def names(groups):
    if not isinstance(groups, list):
        raise ValueError("expected a list of named steps")
    result = set()
    for group in groups:
        if not isinstance(group, dict) or group.keys() != {"suite", "step", "reason", "reference", "fields"}:
            raise ValueError("each name requires suite, step, reason, reference and fields")
        for key in ("suite", "step", "reason", "reference"):
            if not isinstance(group[key], str) or not group[key].strip():
                raise ValueError(f"empty {key}")
        if not isinstance(group["fields"], list) or not group["fields"]:
            raise ValueError("empty field list")
        for field in group["fields"]:
            item = signature(group["suite"], group["step"], field)
            if item in result:
                raise ValueError(f"duplicate name for {item[:3]}")
            result.add(item)
    return result


def difference(row):
    if not isinstance(row, dict) or not all(isinstance(row.get(k), str) and row[k] for k in ("suite", "case", "path")):
        raise ValueError("missing suite, case or path in replay")
    step = row["case"]
    prefix = "/" + step.replace("~", "~0").replace("/", "~1") + "/"
    if not row["path"].startswith(prefix):
        raise ValueError(f"case disagrees with path {row['path']}")
    field = observation(row)
    field["path"] = row["path"][len(prefix) - 1:]
    return signature(row["suite"], step, field)


def check(lines, groups):
    expected = names(groups)
    found = Counter()
    totals = {}
    cases = {}
    counts = Counter()
    for raw in lines:
        line = raw.strip()
        if not line:
            continue
        match = SUMMARY.fullmatch(line)
        if match:
            suite, steps, fields, changed = match.groups()
            if suite in totals or int(steps) <= 0 or int(steps) < int(changed):
                raise ValueError(f"invalid or duplicate summary for {suite}")
            totals[suite] = int(fields), int(changed)
        else:
            item = difference(decode(line))
            found[item] += 1
            counts[item[0]] += 1
            cases.setdefault(item[0], set()).add(item[1])
    if not totals or counts.keys() - totals.keys():
        raise ValueError("missing replay summary")
    for suite, total in totals.items():
        if (counts[suite], len(cases.get(suite, ()))) != total:
            raise ValueError(f"incomplete or inconsistent results for {suite}")
    needed = {item for item in expected if item[0] in totals}
    errors = []
    for item, count in found.items():
        if item not in needed:
            errors.append(("unnamed", *item[:3]))
        elif count != 1:
            errors.append(("repeated", *item[:3]))
    errors.extend(("unused", *item[:3]) for item in sorted(needed - found.keys()))
    return errors


def records(path):
    """Accept a combined stream or a lab full-N.txt with its matching out-N.txt."""
    match = re.fullmatch(r"full-(\d+)\.txt", path.name)
    if not match:
        yield from path.read_text(encoding="utf-8").splitlines()
        return
    number = match[1]
    lines = path.read_text(encoding="utf-8").splitlines()
    request = path.with_name(f"ask-{number}.txt")
    if request.exists():
        words = request.read_text(encoding="utf-8").split()
        suites = [m[1] for line in lines if (m := SUMMARY.fullmatch(line.strip()))]
        if not words or words[0] != "replay" or sorted(words[1:]) != sorted(suites):
            raise ValueError(f"incomplete replay in {path}")
    yield from lines
    yield from path.with_name(f"out-{number}.txt").read_text(encoding="utf-8").splitlines()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results", nargs="+", type=Path)
    parser.add_argument("--names", type=Path, default=DEFAULT)
    args = parser.parse_args()
    try:
        groups = decode(args.names.read_text(encoding="utf-8"))
        errors = check((line for path in args.results for line in records(path)), groups)
    except (OSError, ValueError) as exc:
        print(exc, file=sys.stderr)
        return 2
    for reason, suite, step, path in errors:
        print(f"{reason} {suite}/{step}{path}", file=sys.stderr)
    return int(bool(errors))


if __name__ == "__main__":
    sys.exit(main())
