"""Check full replay logs against a closed list of exact differences."""

import argparse
from collections import ChainMap, Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re
import sys


SUMMARY = re.compile(r"([\w-]+) (\d+) steps, (\d+) differences? in (\d+) cases?")
SEGMENT = r"(?:/(?:[^/~*?\[\]{}]|~[01])+)"
FIELD = re.compile(r"/(?:responses|rows|messages|late)" + SEGMENT + "+")
CONNECT = re.compile(r"/connect" + SEGMENT + "*")
# The release accepts these and no others, so this command has no list of its own.
DEFAULT = Path(__file__).resolve().parents[3] / "online/server/differences.json"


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


WHOLE_ROW = re.compile(r"/[^/]+/(?:late/)?rows/\d+")
UUID4 = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}")


def connection(step, path):
    return step == "opening" and CONNECT.fullmatch(path)


def extra(row):
    return (row.get("expected") == {"$absent": True} and "table" not in row
            and not connection(row.get("case"), row.get("path", ""))
            and WHOLE_ROW.fullmatch(row.get("path", "")))


def generated_ids(rows):
    """Bind a fresh UUID only to its exact inserted row in this step."""
    result = {}
    for row in rows:
        if not isinstance(row, dict) or not all(isinstance(row.get(k), str) and row[k] for k in ("suite", "case", "path")):
            raise ValueError("missing suite, case or path in replay")
        value = row.get("actual")
        if not extra(row) or not isinstance(value, dict) or value.get("before") is not None:
            continue
        after = value.get("after")
        identity = after.get("id") if isinstance(after, dict) else None
        if isinstance(identity, str) and UUID4.fullmatch(identity):
            step = result.setdefault((row["suite"], row["case"]), {})
            if identity in step:
                raise ValueError("ambiguous generated ID")
            step[identity] = "/" + row["path"].split("/", 2)[2]
    return result


def references(value, ids):
    if isinstance(value, str) and value in ids:
        return {"$generatedAt": ids[value]}
    if isinstance(value, dict):
        if "$generatedAt" in value:
            raise ValueError("reserved generated ID marker")
        return {k: references(v, ids) for k, v in value.items()}
    if isinstance(value, list):
        return [references(v, ids) for v in value]
    return value


def observation(row, generated=None):
    """Under the name of a suite `generated` has the rows of its earlier steps. A later one can show them, for example a letter."""
    field = {key: row[key] for key in ("table", "primaryKey") if key in row}
    for key in ("expected", "actual"):
        if key not in row:
            raise ValueError(f"missing {key}")
        value = row[key]
        if key == "actual" and extra(row):
            if not isinstance(value, dict) or not value.get("table") or "primaryKey" in field:
                raise ValueError("missing extra row")
            before, after = value.get("before"), value.get("after")
            if not isinstance(before, dict) and not isinstance(after, dict):
                raise ValueError("missing extra row values")
            operation = "insert" if before is None else "delete" if after is None else "update"
            field[operation] = value["table"]
        if key == "actual" and generated:
            value = references(value, ChainMap(generated.get((row["suite"], row["case"]), {}), generated.get(row["suite"], {})))
        field[key] = compact(value)
    return field


def signature(suite, step, field):
    """An exact relative JSON pointer plus both values and the identity of a changed row."""
    if not isinstance(field, dict) or not isinstance(field.get("path"), str):
        raise ValueError("missing field path")
    path = field["path"]
    if not FIELD.fullmatch(path) and not connection(step, path):
        raise ValueError(f"expected a literal replay field at {suite}/{step}{path}")
    keys = {"path", "expected", "actual"}
    if path.startswith(("/rows/", "/late/rows/")):
        # An extra mutation has no recording key. Compare the entire before and after images.
        operations = {"insert", "update", "delete"} & field.keys()
        if (re.fullmatch(r"/(?:late/)?rows/\d+", path) and field.get("expected") == {"$absent": True}
                and len(operations) == 1 and all(isinstance(field[k], str) and field[k] for k in operations)):
            keys.update(operations)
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
        # Where either order of two things is right, a step names the race and the fields of the other order.
        race = {"race", "other"} if isinstance(group, dict) and "race" in group else set()
        if not isinstance(group, dict) or group.keys() != {"suite", "step", "reason", "reference", "fields"} | race:
            raise ValueError("each name requires suite, step, reason, reference and fields, and a race its other order")
        for key in ("suite", "step", "reason", "reference", *race - {"other"}):
            if not isinstance(group[key], str) or not group[key].strip():
                raise ValueError(f"empty {key}")
        # One order of a race can match the recording, but not both.
        fields, other = group["fields"], group.get("other", [])
        if not isinstance(fields, list) or not isinstance(other, list) or not (fields or other):
            raise ValueError("empty field list")
        # The other order takes the place of `fields`, so each list is checked for itself.
        for field in fields:
            add(result, group, field)
        turned = set()
        for field in other:
            add(turned, group, field)
    return result


def add(result, group, field):
    item = signature(group["suite"], group["step"], field)
    if item in result:
        raise ValueError(f"duplicate name for {item[:3]}")
    result.add(item)


ROW = re.compile(r"^(/(?:late/)?rows/)\d+(?=/|$)")


def root(step):
    return "/" + step.replace("~", "~0").replace("/", "~1")


def difference(row, generated=None, target=None):
    if not isinstance(row, dict) or not all(isinstance(row.get(k), str) and row[k] for k in ("suite", "case", "path")):
        raise ValueError("missing suite, case or path in replay")
    step = row["case"]
    prefix = root(step)
    # The initial socket messages have no step prefix. Late changes still use /opening/late.
    path = row["path"]
    if path.startswith(prefix + "/") and not connection(step, path[len(prefix):]):
        path = path[len(prefix):]
    elif not connection(step, path):
        raise ValueError(f"case disagrees with path {row['path']}")
    field = observation(row, generated)
    field["path"] = path
    if target is not None:
        field["path"] = ROW.sub(target, field["path"], count=1)
    return signature(row["suite"], step, field)


def match_rows(step, rows, expected, generated):
    """Try a bijection of whole row positions within one step, phase and table. It gives the named place of each new ID."""
    ids = generated.get(step, {})
    if len(rows) != len(expected):
        return None
    blocks = defaultdict(list)
    pools = {}
    slots = defaultdict(set)
    fixed = []
    for row, item in rows:
        path = item[2]
        match = ROW.match(path)
        if not match:
            fixed.append((row, None))
            continue
        table = row["actual"]["table"] if extra(row) else row["table"]
        source = match[0]
        pool = match[1], table
        if pools.setdefault(source, pool) != pool:
            return None
        slots[pool].add(source)
        blocks[source].append(row)

    # Bind inserts before comparing anything that can refer to them. A choice
    # is valid only if all references (including replies) agree with it.
    inserts = {path: identity for identity, path in ids.items()}
    if len(inserts) != len(ids):
        return None
    # Check independent inserts immediately to prune the search.
    dependencies = {source: ids.keys() & set(UUID4.findall(json.dumps(blocks[source])))
                    for source in inserts}
    order = sorted(blocks, key=lambda source: len(dependencies[source]) if source in inserts else len(ids) + 1)
    bound = {}
    places = ChainMap({step: bound}, generated)

    def assign(index, pending, remaining):
        if index == len(order):
            return not remaining
        source = order[index]
        choices = slots[pools[source]]
        # By number, so that equal rows keep their order.
        for target in sorted(choices, key=lambda place: int(place.rpartition("/")[2])):
            if source in inserts:
                bound[inserts[source]] = target
            fields = [(row, target) for row in blocks[source]]
            if len(bound) == len(ids):
                ready, deferred = pending + fields, []
            elif dependencies[source] <= bound.keys():
                ready, deferred = fields, pending
            else:
                ready, deferred = [], pending + fields
            items = {difference(row, places, dest) for row, dest in ready}
            choices.remove(target)
            if len(items) == len(ready) and items <= remaining and assign(index + 1, deferred, remaining - items):
                return True
            if source in inserts:
                del bound[inserts[source]]
            choices.add(target)
        return False

    return bound if assign(0, fixed, expected) else None


def check(lines, groups):
    expected = names(groups)
    found = Counter()
    totals = {}
    cases = {}
    counts = Counter()
    rows = []
    for raw in lines:
        line = raw.strip()
        if not line:
            continue
        match = SUMMARY.fullmatch(line)
        if match:
            suite, steps, fields, changed = match.groups()
            if suite in totals or int(steps) <= 0:
                raise ValueError(f"invalid or duplicate summary for {suite}")
            totals[suite] = int(steps), int(fields), int(changed)
        else:
            rows.append(decode(line))
    generated = generated_ids(rows)
    by_step = defaultdict(list)
    for row in rows:
        by_step[row["suite"], row["case"]].append(row)
        counts[row["suite"]] += 1
        cases.setdefault(row["suite"], set()).add(row["case"])
    if not totals or counts.keys() - totals.keys():
        raise ValueError("missing replay summary")
    for suite, (steps, fields, changed) in totals.items():
        # The replay counts opening as a differing case, outside the recorded steps.
        seen = cases.get(suite, set())
        if counts[suite] != fields or len(seen) != changed or len(seen - {"opening"}) > steps:
            raise ValueError(f"incomplete or inconsistent results for {suite}")
    needed = {item for item in expected if item[0] in totals}
    for step, fields in by_step.items():
        fields = [(row, difference(row, generated)) for row in fields]
        items = [item for _, item in fields]
        places = generated.get(step, {})
        if any(item not in needed for item in items):
            wanted = {item for item in needed if item[:2] == step}
            matched = match_rows(step, fields, wanted, generated)
            if matched is not None:
                items, places = wanted, matched
        found.update(items)
        for identity, place in places.items():
            generated.setdefault(step[0], {}).setdefault(identity, root(step[1]) + place)
    errors = []
    for item, count in found.items():
        if item not in needed:
            errors.append(("unnamed", *item[:3]))
        elif count != 1:
            errors.append(("repeated", *item[:3]))
    errors.extend(("unused", *item[:3]) for item in sorted(needed - found.keys()))
    return errors


TIE = "seasons", "admin-seasons-merge-1"
SEASON_TIE = "season tie"


def season_tie(groups):
    """The same names with the tie the other way round."""
    # Equal scores sort by descending freshly generated player UUID. The account
    # view and the two archives must all reflect the same order in every category.
    paths = {(TIE[1], "/rows/71/after/leaderboard_ranks"): 2,
             (TIE[1], "/rows/72/after/leaderboard_ranks"): 1,
             ("auth-season-archives-a", "/responses/0/json/archives/0/leaderboardRanks"): 2}
    categories = {key: set() for key in paths}
    result = []
    for group in groups:
        if group["suite"] != "seasons":
            result.append(group)
            continue
        fields = []
        for field in group["fields"]:
            prefix, _, category = field["path"].rpartition("/")
            key = group["step"], prefix
            if key not in paths or field["actual"] != paths[key] or field["expected"] != {"$absent": True}:
                raise ValueError("review the named season tie")
            categories[key].add(category)
            fields.append(dict(field, actual=3 - paths[key]))
        result.append(dict(group, fields=fields))
    first, second, account = categories.values()
    if not (len(first) == 17 and first == second == account):
        raise ValueError("incomplete season tie")
    return result


def races(groups):
    """The step of each race, where either order of two things is right."""
    found = {}
    for group in groups:
        step = group["suite"], group["step"]
        race = group.get("race", SEASON_TIE if step == TIE else None)
        if race in found:
            raise ValueError("race named twice")
        if race:
            found[race] = step
    return found


def other_order(groups, race):
    """The names when this race comes out the other way round."""
    if race == SEASON_TIE:
        return season_tie(groups)
    return [dict(group, fields=group["other"], other=group["fields"]) if group.get("race") == race else group
            for group in groups]


def compare(lines, groups):
    """The errors, and for each suite the races that came out in the other order than listed."""
    lines, turned = list(lines), {}
    errors = check(lines, groups)
    for race, step in races(groups).items():
        if step in {error[1:3] for error in errors}:
            other = other_order(groups, race)
            fewer = check(lines, other)
            if len(fewer) < len(errors):
                errors, groups = fewer, other
                turned.setdefault(step[0], []).append(race)
    return errors, turned


def files(path):
    """The files of one output: a combined stream, or a lab full-N.txt with its matching out-N.txt."""
    match = re.fullmatch(r"full-(\d+)\.txt", path.name)
    return [path, path.with_name(f"out-{match[1]}.txt")] if match else [path]


def summaries(lines):
    return [m for line in lines if (m := SUMMARY.fullmatch(line.strip()))]


def records(path):
    """Require every explicitly requested suite. A bare replay lets the lab choose its suites."""
    parts = files(path)
    lines = [line for part in parts for line in part.read_text(encoding="utf-8").splitlines()]
    request = path.with_name(path.name.replace("full-", "ask-"))
    if len(parts) > 1 and request.exists():
        words = request.read_text(encoding="utf-8").split()
        suites = [m[1] for m in summaries(lines)]
        if not suites or not words or words[0] != "replay" or (words[1:] and sorted(words[1:]) != sorted(suites)):
            raise ValueError(f"incomplete replay in {path}")
    return lines


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results", nargs="+", type=Path)
    parser.add_argument("--names", type=Path, default=DEFAULT)
    args = parser.parse_args()
    try:
        groups = decode(args.names.read_text(encoding="utf-8"))
        lines = [line for path in args.results for line in records(path)]
        errors, turned = compare(lines, groups)
    except (OSError, ValueError) as exc:
        print(exc, file=sys.stderr)
        return 2
    read = [int(m[2]) for m in summaries(lines)]
    print(f"{len(read)} suites with {sum(read)} steps")
    for suite, found in turned.items():
        print(f"{suite}: {', '.join(found)} in the other order", file=sys.stderr)
    for reason, suite, step, path in errors:
        print(f"{reason} {suite}/{step}{path}", file=sys.stderr)
    return int(bool(errors))


if __name__ == "__main__":
    sys.exit(main())
