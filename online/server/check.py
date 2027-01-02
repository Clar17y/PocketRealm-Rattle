"""Compare the release records with the sources and regenerate every reported number in memory."""
from collections import Counter, defaultdict
import hashlib
import math
import re
import sys

import record
from steps import (CUTS, HERE, PROGRAMS, RECOVERY, RESULTS, ROOT, SERVICES, STEPS, WITH_POSTGRES, callers, expected, inputs,
                   named, read, stated, trial_cases, trials)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digests(*values):
    return all(re.fullmatch("[0-9a-f]{64}", value) for value in values)


def validate(records, base, current):
    require(set(records) == set(STEPS), "incomplete release")
    for name, entry in records.items():
        require(entry == record.seal(entry), f"altered {name} record")
        require(entry["input"] == current and digests(entry["log"]), f"stale {name}")
        require(entry["runs"] > len(entry["failed"]) and digests(*entry["failed"]), f"wrong number of runs of {name}")
    data = {k: v["result"] for k, v in records.items()}
    require(data["sources"] == base["client"], "foreign source changed")
    require(data["faults"] == base["plan"], "fault coverage changed")
    proof = data["prove"]
    require(proof["tests"] == record.test_labels() and proof["axioms"] == [], "proof or test coverage changed")
    require(proof["programs"].keys() == PROGRAMS.keys() and digests(*proof["programs"].values()),
            "missing program digest")
    require(proof["bytes"].keys() == proof["programs"].keys() and type(proof["earlier_results"]) is bool
            and all(type(n) is int and n > 0 for n in [*proof["bytes"].values(), proof["seconds"]]), "incomplete build")
    image = records["trials"].get("image")
    require(isinstance(image, str) and re.fullmatch(record.IMAGE, image), "invalid PostgreSQL image")
    for name in WITH_POSTGRES:
        require(records[name]["programs"] == proof["programs"], f"{name} ran other programs than the proved ones")
        require(records[name]["image"] == image, f"{name} ran with another PostgreSQL image than trials")
    compared = data["compare"]
    outcomes = ("api", "routed", "state", "unreadable")
    require(set(compared) == {*outcomes, "deferred", "routes", "generated", "live", "letters", "mail", "pvp", "friends"}
            and sum(compared[k] for k in outcomes) == sum(row["requests"] for row in base["suites"].values())
            and compared["deferred"] == sum(row.get("deferred", 0) for row in base["suites"].values())
            and compared["deferred"] <= compared["state"]
            and compared["routes"] == base["routes"] and all(type(n) is int and n > 0 for n in compared.values()),
            "incomplete comparison")
    require(all(compared[name] == result["rows"] for name, result in record.rule_records().items()),
            "comparison disagrees with the game records")
    trial = data["trials"]
    require(trial["runs"] == trials() and trial["cases"] == trial_cases(), "incomplete trials")
    require(type(trial["discord_refusals"]) is int and trial["discord_refusals"] == record.discord_refusals(),
            "incomplete Discord field refusals")
    require(trial["bootstrap"] == base["bootstrap"], "first page differs from recordings")
    core = trial["core"]
    times = ("slowest_ms", "read_ms", "killed_ms", "receipt_ms", "unknown_seconds", "ready_ms", "deadlock_ms")
    require(core.keys() == {"other_actions", "cut_ms", "ended", "saved", "asked", *times} and set(core["cut_ms"]) == set(CUTS)
            and all(type(n) is int and n >= 0 for n in [*(core[t] for t in times), *core["cut_ms"].values()])
            and core["other_actions"] == 50 and core["slowest_ms"] <= 1000
            and core["unknown_seconds"] >= 14 and core["deadlock_ms"] >= 900
            # Five cuts, 40 players with at least 25 actions, and at most one action of each worker is given up.
            and core["ended"] >= 5 and core["asked"] >= 1000 and 0 <= core["asked"] - core["saved"] <= 4,
            "inconsistent core trial")
    require(trial["recovery"] == RECOVERY, "incomplete recovery checks")
    require([(r["players"], r["seed"]) for r in trial["storm"]] == [(40, 51), (200, 202)]
            and all(r["requests"] > 0 and r["kills"] == 2 and r["abandoned"] > 0 and r["probes"] > 0 and r["audits"] == 5 and elapsed(r["maximum"])
                    for r in trial["storm"]), "incomplete storm")
    check_load(trial["load"])
    scales = [(int(size), mode) for cmd in trial["runs"] if cmd.startswith("awards_scale.py ")
              for size, mode in [cmd.split()[2:]]]
    require([(row["characters"], row["mode"]) for row in trial["scale"]] == scales
            and scales[-2:] == [(base["world"], "weekly"), (base["world"], "end")]
            and all(valid_scale(row) for row in trial["scale"]), "missing or invalid scale trials")
    end = trial["scale"][-1]
    require(len(end["seconds"]) == len(end["remaining"]) > 1 and end["remaining"][-1] == 0,
            "missing season-end restart")
    require(trial["statements"] == stated(), "other statement counts than in STATEMENTS.md")
    delayed = trial["delayed_merge"]
    require(delayed["seconds"] >= 6 and delayed["merged"] == 0 and delayed["errors"] == ["1 characters remaining"],
            "wrong result after admission delay")
    require(len(trial["merge"]) > 1, "missing season merge portion")
    check_portions(trial["merge"], base["season"])
    queue = trial["backlog"]
    require([queue[k] for k in ("blocked", "free", "expeditions", "logs", "sites")] == [3000, 50, 6500, 5000, 10000],
            "season backlog fixture changed")
    check_portions(queue["portions"], queue["free"])
    require(0 < queue["blocked_statements"] < 30, "missing or excessive blocked merge statements")
    wheel = trial["roulette"]
    require(wheel["winners"] == 3000 and 0 < wheel["statements"] < 40 and wheel["seconds"] > 0,
            "inconsistent roulette result")
    require(data["replay"] == totals_for(base, data["replay"]), "missing suite, extra difference or wrong count")
    require(record.encode(data["bot"]) == record.encode(base["bot"]), "incomplete bot replay or wrong count")


def check_portions(portions, left):
    for portion in portions:
        left -= portion["merged"]
        require(portion["merged"] > 0 and left == portion["left"] and portion["seconds"] >= 0, "inconsistent season merge")
    require(left == 0, "missing season merge portion")


def elapsed(value):
    return (type(value) is int or (type(value) is float and math.isfinite(value))) and value >= 0


def valid_scale(row):
    def samples(name, count):
        values = row.get(name)
        return isinstance(values, list) and len(values) == count and all(map(elapsed, values))

    if row["mode"] == "end":
        return samples("seconds", len(row["remaining"]))
    small = row["characters"] == 1000
    return (samples("summary_ms", 2 if small else 1)
            and samples("weekly_seconds", 2 if row["mode"] == "weekly" else 0)
            and (not small or (elapsed(row.get("alone_ms")) and elapsed(row.get("busy_ms")))))


def check_load(samples):
    require([r["kind"] for r in samples] == ["read", "write"], "missing load sample")
    for row in samples:
        allowed = {"200", "429"} if row["kind"] == "read" else {"200"}
        counts = row["statuses"]
        require(row["clients"] == 10 and row["workers"] == 8 and row["requests"] > 0
                and all(elapsed(row.get(k)) for k in ("seconds", "p50", "p95", "p99", "max"))
                and row["p50"] <= row["p95"] <= row["p99"] <= row["max"]
                and counts.keys() <= allowed and all(type(n) is int and n > 0 for n in counts.values())
                and sum(counts.values()) == row["requests"], "load errors")


def totals_for(base, observed=None):
    """The expected counts. A race in the other order has its own, so the record has to say which order it saw."""
    groups = expected()
    turned = {suite: totals["other_order"] for suite, totals in (observed or {}).items() if "other_order" in totals}
    for suite, found in turned.items():
        require(found and len(found) == len(set(found)), "empty or repeated race")
        for race in found:
            require(named.races(groups).get(race, ("",))[0] == suite, "unknown race")
            groups = named.other_order(groups, race)
    fields = Counter(g["suite"] for g in groups for _ in g["fields"])
    changed = Counter(g["suite"] for g in groups if g["fields"])
    return {s: dict(steps=v["steps"], fields=fields[s], changed=changed[s],
                    **({"other_order": turned[s]} if s in turned else {})) for s, v in (base["suites"] | base["later"]).items()}


def table(groups):
    reasons = defaultdict(list)
    for group in groups:
        reason = group["reason"]
        if group["suite"] == "versions":
            # One row for all of them. A step with a remark of its own gets its own row.
            reason = re.sub(r".* commits under the bank lock instead of TURN_STATE_CHANGED\. Balance \d+ to \d+\.",
                            "The bank lock lets the action finish while other clients write. The original ran out of retries.", reason)
        reasons[group["suite"], reason].append(group["step"])
    rows = ["| Suite | Step | Why it differs |", "| --- | --- | --- |"]
    for (suite, reason), steps in sorted(reasons.items()):
        labels = ", ".join(f"`{step}`" for step in steps)
        rows.append(f"| `{suite}` | {labels} | {reason} |")
    return "\n".join(rows)


def seen(suites):
    """The counts of the earlier run, and which places came out in the other order."""
    turned = [f"`{suite}` ({', '.join(totals['other_order'])})" for suite, totals in suites.items() if "other_order" in totals]
    counts = " at ".join(str(sum(totals[key] for totals in suites.values())) for key in ("fields", "changed"))
    return counts + (f", with {' and '.join(turned)} in the other order" if turned else "")


PENDING = "Follows with the release."


def pending(text):
    """A draft has no results, so a paragraph that needs one says only that. Neighbours say it once."""
    blocks = [PENDING if "@@" in block else block for block in text.split("\n\n")]
    return "\n\n".join(block for before, block in zip([None, *blocks], blocks) if (before, block) != (PENDING, PENDING))


LINK = "**[The online server](online/server/REPORT.md)**"
DRAFT = " (draft, the results follow with the release)"


def labelled(readme, draft):
    """The README says beside its link whether the report has results."""
    before, after = readme.replace(LINK + DRAFT, LINK).split(LINK)
    return before + LINK + (DRAFT if draft else "") + after


# The program `online` of the latest evening in the browser, whose log is unpublished.
EVENING = "6d2232c1a2fcad69110bb554def2b394ec9d1ba7f3eea621077278d2a600f014"


def measured(program):
    """Whether every published speed test ran this program."""
    runs = [read(path)["servers"] for path in (ROOT / "online/reference/measurements").glob("*/*/run.json")]
    used = {servers["candidate"]["sha256"] for servers in runs if "candidate" in servers}
    require(len(used) == 1, "speed tests of no program or of several")
    return "the same" if used == {program} else "another build of"


def render(base, records):
    history = base["storm_history"]
    failed, repeated = base["sample"]
    website = read(RESULTS / "website-sample.json")
    observed = read(RESULTS / "observations.json")
    chapters = website["chapters"].values()
    plan = base["plan"]
    cases = trial_cases()
    runs = trials()
    trip = stated()["explore"]
    values = {"FILES": base["client"]["files"], "COMMIT": base["client"]["commit"],
              "BROWSER_STEPS": sum(c["steps"] for c in chapters), "BALANCES": sum(c["checks"] for c in chapters),
              "UNKNOWN_ROUTE": website["unknown"][0], "DENIED": website["unknown"][1], "CLOSE": website["close"],
              "ROUTES": base["routes"], "SUITES": len(base["suites"]),
              "SERVICE_SUITES": sum(name.startswith(SERVICES) for name in base["suites"]),
              "BOT_SUITES": len(base["bot"]), "TICKET_STEPS": base["tickets"], "RUN_STEPS": len(STEPS),
              "OBSERVED_SUITES": len(observed["suites"]),
              "SERIES": observed["commit"], "SEEN": seen(observed["suites"]), "SAMPLE_COMMIT": failed["commit"],
              "TESTS": len(record.test_labels()), "RECOVERY": sum(map(len, RECOVERY.values())),
              "RUNS": len(runs), "SCRIPTS": len({run.split()[0] for run in runs}),
              "CHECKS": len(cases["check.py"]), "STATEMENTS": len(cases["statements.py"]),
              "TABLES": base["bootstrap"]["tables"], "ITEMS": base["bootstrap"]["visible"], "ZONES": base["bootstrap"]["zones"],
              "PROOFS": len(plan["proof"]), "GOOD": len(plan["harmless"]),
              "FAULTS": sum(len(v) for k, v in plan.items() if k.endswith(".py")),
              "SHARED_FAULTS": sum(len(plan[k]) for k in ("link.py", "shared_world.py", "beside.py")),
              "REPAIR_FAULTS": len(plan["repairs.py"]), "NUMBER_FAULTS": len(plan["shared_numbers.py"]),
              "COST_FAULTS": len(plan["shared_costs.py"]), "SCENE_FAULTS": len(plan["scenes.py"]),
              "ATTRIBUTE_FAULTS": len(plan["attributes.py"]), "STAT_PROOFS": sum(name.startswith("shared/stats") for name in plan["proof"]),
              "COMPANION_FAULTS": len(plan["companions.py"]), "TRIP_FAULTS": len(plan["trips.py"]),
              "ANNOUNCED_FAULTS": len(plan["announced.py"]), "HAND_FAULTS": len(plan["by_hand.py"]), "DUNGEON_FAULTS": len(plan["dungeon.py"]),
              "CHEST_FAULTS": len(plan["chests.py"]),
              "PACKET_FAULTS": sum(case in ("packets", "packed", "view") for case in plan["check.py"].values()),
              "TRIP_STATEMENTS": trip[0], "TRIP_WAITS": trip[1],
              "SET_FAULTS": len(plan["raid_sets.py"]), "SET_PROOFS": sum(name.startswith("shared/sets") for name in plan["proof"]),
              "NUMBER_PROOFS": sum(name.startswith("shared/numbers") for name in plan["proof"]),
              "CONTROLS": ", ".join(f"{len(plan[k])} by `{k}`" for k in sorted(plan) if k.endswith(".py")),
              "STEPS": sum(s["steps"] for s in base["suites"].values()),
              "FIELDS": base["fields"], "CHANGED": base["changed"],
              "LATER_FIELDS": sum(len(g["fields"]) for g in expected() if g["suite"] in base["later"]),
              "NAMES": table(expected()), "CAPACITY": base["capacity"],
              "WORLD": f"{base['world']:,}", "SEASON": f"{base['season']:,}",
              "SCALE": ", ".join(f"{r['summary_ms']:,} ms at {r['characters']:,}" for r in base["scale"]),
              "SAMPLE": f"{failed['requests']:,}", "REPEAT": f"{repeated['requests']:,}",
              "SAMPLE_PLAYERS": failed["players"], "SEED": failed["seed"], "CAUGHT": len(failed["caught"]),
              "REFUSED": " and ".join(map(str, failed["expedition_busy_seconds"])),
              "HISTORY": "\n".join("| " + " | ".join(row) + " |" for row in history)}
    if records:
        data = {k: v["result"] for k, v in records.items()}
        proof = data["prove"]
        bot = data["bot"]
        trial = data["trials"]
        core = trial["core"]
        queue = trial["backlog"]
        wheel = trial["roulette"]
        values.update(STATUS="The complete run matched the listed exceptions.",
                      BUILD=f"{proof['seconds']:,}",
                      FOLDER="a folder with results of earlier builds, so a clean build can take longer"
                             if proof["earlier_results"] else "an empty folder",
                      ONLINE=f"{proof['bytes']['online']:,}", STANDSTILL=f"{proof['bytes']['standstill']:,}",
                      DISCORDBOT=f"{proof['bytes']['discordbot']:,}", BOTSTANDSTILL=f"{proof['bytes']['botstandstill']:,}",
                      BOT_CALLS=sum(row.get("calls", 0) for row in bot.values()),
                      DISCORD_REFUSALS=trial["discord_refusals"],
                      BOT_STEPS=sum(row.get("steps", 0) for name, row in bot.items() if not name.startswith("pair-")),
                      PAIR_STEPS=sum(row["steps"] for name, row in bot.items() if name.startswith("pair-")),
                      PAIR_NAMED=sum(row.get("named", 0) for name, row in bot.items() if name.startswith("pair-")),
                      IMAGE=records["trials"]["image"], MEASURED=measured(proof["programs"]["standstill"]),
                      EVENING="the same SHA-256 as" if proof["programs"]["online"] == EVENING else "another SHA-256 than",
                      STEP_RUNS=", ".join(f"`{step}` {records[step]['runs']}" +
                                          (f" ({len(lost)} failed)" if (lost := records[step]["failed"]) else "") for step in STEPS),
                      OTHER=core["other_actions"], SLOWEST=core["slowest_ms"], UNKNOWN=core["unknown_seconds"],
                      ENDED=core["ended"], ASKED=f"{core['asked']:,}", SAVED=f"{core['saved']:,}",
                      BUSY=core["asked"] - core["saved"],
                      EQUAL=sum(data["replay"][name]["steps"] - data["replay"][name]["changed"] for name in base["suites"]),
                      LATER_STEPS=sum(data["replay"][name]["steps"] for name in base["later"]),
                      LATER_EQUAL=sum(data["replay"][name]["steps"] - data["replay"][name]["changed"] for name in base["later"]),
                      LATER_NAMED=sum(data["replay"][name]["changed"] for name in base["later"]),
                      STORM=", ".join(f"{s['players']} players made {s['requests']} requests (slowest {s['maximum']} s)"
                                     for s in trial["storm"]),
                      WEEKLY=max(trial["scale"][-2]["weekly_seconds"]), MERGE=max(p["seconds"] for p in trial["merge"]),
                      FREE=queue["free"], BLOCKED=f"{queue['blocked']:,}",
                      LOCK_SQL=queue["blocked_statements"], WHEEL_SQL=wheel["statements"],
                      WINNERS=f"{wheel['winners']:,}", PAYOUT=round(wheel["seconds"], 3),
                      BACKLOG=round(sum(p["seconds"] for p in queue["portions"]), 3),
                      END=len(trial["scale"][-1]["seconds"]),
                      PAGES=", ".join(f"{row['summary_ms'][0]:,} ms at {row['characters']:,}"
                                      for row in trial["scale"] if row["mode"] == "pages"),
                      PORTIONS=len(trial["merge"]), PROBES=sum(s["probes"] for s in trial["storm"]),
                      READS=trial["load"][0]["requests"], LIMITED=trial["load"][0]["statuses"].get("429", 0),
                      WRITES=trial["load"][1]["requests"], WRITE_P95=trial["load"][1]["p95"])
        for key in ("api", "generated", "routed", "state", "deferred", "unreadable", "live", "letters", "mail", "pvp", "friends"):
            values[key.upper()] = data["compare"][key]
    else:
        values["STATUS"] = "Draft. The release check has not run. Results below come from the earlier runs that the text names."
    text = (HERE / "REPORT.in.md").read_text(encoding="utf8")
    values["CALLERS"] = "\n".join(callers()).replace("](../../online/", "](../../realm/online/")
    for name, value in values.items():
        text = text.replace(f"@@{name}@@", str(value))
    # A draft hides whole paragraphs, including their links.
    for link in re.findall(r"\]\(([^)#]+)(?:#[^)]*)?\)", text):
        require((HERE / link).is_file(), f"missing link {link}")
    if not records:
        text = pending(text)
    require("@@" not in text, "unfilled measurement")
    return text


def check_report(text, base, records):
    require(text == render(base, records), "report differs from its records")


# The 71 suites of a04b8f78 predate the service recordings. Pin the reviewed
# sample including its own suite totals, differences digest and log digests.
OBSERVATIONS = "954e4812a058f8fa3d9c1ae03642a27258f862d58fa8665102209007d9b07f3a"


def check_observations(observed):
    require(hashlib.sha256(record.encode(observed).encode()).hexdigest() == OBSERVATIONS,
            "historical observations changed")


def main(draft=False):
    base = read(RESULTS / "baseline.json")
    require(base == record.baseline(), "changed source, recording, expectation or report template")
    check_observations(read(RESULTS / "observations.json"))
    samples = {"baseline", "observations", "storm-sample", "scale-sample", "website-sample"}
    keys = {path.stem for path in RESULTS.glob("*.json")} - samples
    records = {key: read(RESULTS / f"{key}.json") for key in keys}
    if draft:
        require(not records, "use release mode")
    else:
        validate(records, base, inputs())
    check_report((HERE / "REPORT.md").read_text(encoding="utf8"), base, records)
    readme = (ROOT / "README.md").read_text(encoding="utf8")
    require(readme == labelled(readme, draft), "the link in README.md must say whether the report is a draft")
    print("Draft checked. No release result." if draft else "Release records, report and sources agree.")


if __name__ == "__main__":
    main(sys.argv[1:] == ["--draft"])
