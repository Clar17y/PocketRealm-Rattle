#!/usr/bin/env python3
"""Recompute every figure the overall report quotes, from the checked-in records.

    python3 -B findings/figures.py            # verify figures.json and every page
    python3 -B findings/figures.py --write    # rebuild them after new records

A release is any folder `realm/<area>/results` (or `realm/results`) holding a
`build.json`. A package is any folder with `src/lib.rt`. Neither is listed by
hand, so a new area only needs its own records.

In the pages an invisible comment names the figure behind a number, for example
`690<!--=native_tests_last-->`. To quote a new one, type `?<!--=name-->` and run
with `--write`. A number without such a comment fails the tests, see `unmarked`.
"""
from __future__ import annotations

import argparse
import json
import re
import statistics
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.append(str(ROOT))
from online.reference import timings  # Reads and checks the records of how many people a server bears.
from online.speed import tables as speed  # The same for the versions of New Year's Day 2027.

FIGURES = HERE / "figures.json"
SERVER_REPORT = "online/server/REPORT.md"
AREAS = HERE / "AREAS.md"
MARKED = re.compile(r"(?:[0-9][0-9,.]*[0-9]|[0-9]|\?)<!--=(\w+)-->")
CLAUSE = re.compile(r"^\s*ensures\b", re.M)
SERVER = ROOT / "realm" / "online"
PINNED = "https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/"

# Numbers that belong to another checked-in page: figure -> page and the words around the number.
CITED = {
    "routes": ("README.md", r"all (\d+) method and path pairs"),
    "compiler_hours": ("README.md", r"recorded bootstrap took (\d+) h \d+ min"),
    "compiler_minutes": ("README.md", r"recorded bootstrap took \d+ h (\d+) min"),
    "hit_chances": ("README.md", r"changed (\d+) hit chances"),
    "potion_rounds": ("boss/results/REPORT.md", r"failed (\d+) rounds"),
    "regen_tests": ("regen/README.md", r"Failures in (\d+) original tests"),
    "fault_set_s_before": ("proofbatch/README.md", r"from (\d+) to \d+ seconds"),
    "fault_set_s_after": ("proofbatch/README.md", r"from \d+ to (\d+) seconds"),
    "workloads": ("evidence/README.md", r"covers (\d+) workloads"),
    "workload_comparisons": ("evidence/README.md", r"Result across (\d+) comparisons"),
    "rattle_beats_node": ("evidence/README.md", r"lower median than numeric Node in (\d+)"),
    "rust_beats_rattle": ("evidence/README.md", r"lower median than Rattle in (\d+)"),
    "later_rattle_beats_node": ("synthesis/RESULTS.md", r"Warm computation \| Numeric Node \| (\d+) \|"),
    "later_node_beats_rattle": ("synthesis/RESULTS.md", r"Warm computation \| Numeric Node \| \d+ \| (\d+) \|"),
    "later_rust_beats_rattle": ("synthesis/RESULTS.md", r"Warm computation \| Rust \| \d+ \| (\d+) \|"),
    "bridge_original_ms": ("turnbridge/results/REPORT.md", r"median of ([\d.]+) ms with the original calculator"),
    "bridge_rattle_ms": ("turnbridge/results/REPORT.md", r"original calculator and ([\d.]+) ms"),
    "early_check_s_low": ("realm/results/REPORT.md", r"([\d.]+) seconds after the clock correction"),
    "early_check_s_high": ("realm/atlas/results/REPORT.md", r"full script ran for ([\d,.]+) seconds"),
    "room_fights": ("realm/rooms/results/REPORT.md", r"exposed (\d+) differences"),
    "room_order": ("realm/rooms/results/REPORT.md", r"(\d+) comparisons against the earlier program differed"),
    "room_save_bytes": ("realm/rooms/results/REPORT.md", r"small sites used ([\d,]+) bytes"),
    "save_kib": ("realm/vault/results/REPORT.md", r"(\d+) KiB campaign limit"),
    "letter_characters": ("realm/mail/results/REPORT.md", r"refused a message of ([\d,]+) characters"),
    "gear_start": ("realm/kit/results/REPORT.md", r"started items at just ([\d.]+) durability"),
    "old_point_limit": ("realm/rewards/results/REPORT.md", r"allowed only (\d+) total points"),
    "altered_diagnostics": ("realm/badges/results/REPORT.md", r"refused (\d+) altered copies"),
    "friend_pages": ("realm/friends/results/REPORT.md", r"On (\d+) character pages"),
    "friend_forms": ("realm/friends/results/REPORT.md", r"pages with (\d+) forms"),
    "test_limit_s_before": ("realm/encounters/results/REPORT.md", r"took longer than its (\d+) seconds"),
    "test_limit_s": ("realm/app/BUILD.bazel", r'args = \["(\d+)"\]'),
    "full_save_level": ("realm/encounters/results/REPORT.md", r"played alone up to level (\d+)"),
    "full_save_bytes": ("realm/encounters/results/REPORT.md", r"went from ([\d,]+) to [\d,]+ bytes"),
    "cleared_save_bytes": ("realm/encounters/results/REPORT.md", r"went from [\d,]+ to ([\d,]+) bytes"),
    "unseen_log_words": ("realm/raids/results/REPORT.md", r"so (\d+) changed words went unnoticed"),
    "casino_gold_before": ("realm/casino/results/REPORT.md", r"turned ([\d,]+) gold into"),
    "casino_gold_after": ("realm/casino/results/REPORT.md", r"gold into ([\d,]+)\."),
    "silent_ms_before": ("realm/connections/results/REPORT.md", r"\| 10 silent \| ([\d,]+) \("),
    "silent_ms_after": ("realm/connections/results/REPORT.md", r"\| 10 silent \| [\d,]+ \([\d,]+\) \| (\d+) \("),
    "health_limit_before": ("realm/vex/results/REPORT.md", r"native libraries allowed only (\d+)"),
    "health_limit": ("realm/vex/results/REPORT.md", r"puts it at \*\*(\d+)\*\*"),
    "wear_hits": ("realm/siteplay/results/REPORT.md", r"proved for up to (\d+) hits"),
    "arena_states": ("realm/pvp/results/REPORT.md", r"All (\d+) ended with the same campaigns"),
    "season_stops": ("realm/seasons/results/REPORT.md", r"All (\d+) interrupted steps ended"),
    "season_lost_notices": ("realm/seasons/results/REPORT.md", r"in (\d+) of them the notice about the week was lost"),
    "journal_rounds": ("realm/tactics/results/REPORT.md", r"Across ([\d,]+) rounds"),
    "journal_entries": ("realm/tactics/results/REPORT.md", r"all ([\d,]+) entries matched"),
    "wiki_contradictions": ("realm/wiki/results/REPORT.md", r"contradicts its own game in (\d+) places"),
    "wiki_pages": ("realm/wiki/results/REPORT.md", r"on (\d+) wiki pages"),
    "wiki_drawn": ("realm/wiki/results/REPORT.md", r"we drew (\d+) statements at random"),
    "play_test_requests": ("realm/connections/results/REPORT.md", r"play test sent about ([\d,]+) requests"),
    "online_routes": ("online/README.md", r"row changes for (\d+) routes"),
    "excluded_routes": ("online/README.md", r"and (\d+) under `excluded`"),
    "champion_days": ("realm/online/HOSTING.md", r"sells (\d+) days of Champion access"),
    "service_suites": ("online/README.md", r"Another (\d+) suites record all of them"),
    "service_steps": ("online/reference/README.md", r"Discord \(\d+\), ([\d,]+) steps in all"),
    "bot_steps": ("online/server/REPORT.md", r"expectations for ([\d,]+) standalone steps"),
    "bot_calls": ("online/server/REPORT.md", r"standalone steps, ([\d,]+) pure calls"),
    "pair_steps": ("online/server/REPORT.md", r"pure calls and ([\d,]+) paired steps"),
    "discord_routes": ("online/README.md", r"(\d+) for Discord, the callback"),
    "original_tables": ("online/reference/README.md", r"changes across (\d+) PostgreSQL tables"),
    "stored_digits": ("realm/online/parts/battle/CONTRACT.md", r"keeps (\d+) significant digits"),
    "server_test_targets": ("online/server/REPORT.md", r"requires (\d+) passing test targets"),
    "replay_suites": ("online/reference/README.md", r"steps across (\d+) suites\."),
    "server_steps": ("online/server/REPORT.md", r"suites and ([\d,]+) steps"),
    "server_steps_equal": ("online/server/REPORT.md", r"In the replay ([\d,]+) steps match completely"),
    "server_steps_changed": ("online/server/REPORT.md", r"list has [\d,]+ fields at (\d+)\s+steps"),
    "server_fields": ("online/server/REPORT.md", r"list has ([\d,]+) fields at"),
    "suites_before_walks": ("online/reference/README.md", r"4 in a (\d+)th, `ranks`"),
    "walks_all": ("online/server/REPORT.md", r"We recorded (\d+) such walks"),
    "walks_steps": ("online/server/REPORT.md", r"replayed their ([\d,]+) steps"),
    "walks_equal": ("online/server/REPORT.md", r"(\d+) walks had\s+no difference"),
    "walks_differing": ("online/server/REPORT.md", r"In the other \d+ walks (\d+) steps differed"),
    "walks_guilds": ("online/server/REPORT.md", r"For the guilds we made (\d+) more\s+recordings"),
    "evening_minutes": ("online/server/REPORT.md", r"played on the Rattle server for (\d+) minutes"),
    "evening_minutes_original": ("online/server/REPORT.md", r"on the original for (\d+) minutes"),
    "evening_requests": ("online/server/REPORT.md", r"sent ([\d,]+) requests to the Rattle server"),
    "evening_changes": ("online/server/REPORT.md", r"requests to the Rattle server, and ([\d,]+) of them changed something"),
    "evening_two_minutes": ("online/server/REPORT.md", r"the same twelve players spent (\d+) minutes"),
    "evening_two_errors": ("online/server/REPORT.md", r"Another (\d+) requests got 500 when two heroes"),
    "evening_two_requests": ("online/server/REPORT.md", r"They sent ([\d,]+) requests, and [\d,]+ of them changed something\."),
    "evening_three_minutes": ("online/server/REPORT.md", r"they also spent (\d+) minutes on `online` of `[0-9a-f]{8}`"),
    "evening_three_requests": ("online/server/REPORT.md", r"broken connections they sent ([\d,]+) requests"),
    "evening_four_minutes": ("online/server/REPORT.md", r"On 29 December they played for (\d+) minutes"),
    "evening_four_requests": ("online/server/REPORT.md", r"The browsers sent ([\d,]+)\s+requests"),
    "evening_four_errors": ("online/server/REPORT.md", r"Another (\d+) requests got 500\. For twelve tickets"),
    "agents_minutes": ("online/server/REPORT.md", r"ten AI agents shared one world for up to (\d+) minutes"),
    "agents_remarks": ("online/server/REPORT.md", r"They wrote down (\d+) remarks"),
    "unit_tests_read": ("online/server/REPORT.md", r"with ([\d,]+) unit tests of the original"),
    "unit_tests_same": ("online/original_tests/README.md", r"\| \*\*Total\*\* \| \*\*[\d,]+\*\* \| \*\*([\d,]+)\*\*"),
    "unit_differences": ("online/server/REPORT.md", r"\[(\d+) more differences\]"),
    "unit_differences_better": ("online/server/REPORT.md", r"(\d+) of them are better in the original"),
    "unit_differences_played": ("online/server/REPORT.md", r"can meet (\d+) of the \d+ in normal play"),
    "unit_repairs": ("online/server/REPORT.md", r"The \[(\d+) repairs\]"),
    "unit_entries_repaired": ("online/server/REPORT.md", r"\) cover (\d+) entries"),
    "second_clicks_server": ("online/server/REPORT.md", r"\d+ of (\d+) second clicks counted on the Rattle server"),
    "second_clicks_counted_server": ("online/server/REPORT.md", r"(\d+) of \d+ second clicks counted on the Rattle server"),
    "second_clicks_original": ("online/server/REPORT.md", r"counted on the Rattle server and \d+ of (\d+)\s+on the original"),
    "second_clicks_counted_original": ("online/server/REPORT.md", r"counted on the Rattle server and (\d+) of \d+\s+on the original"),
    "build_seconds": ("online/server/REPORT.md", r"from an empty folder took ([\d,]+) seconds"),
    "program_bytes": ("online/server/REPORT.md", r"programs `online` with ([\d,]+) bytes"),
    "server_proof_faults": ("online/server/REPORT.md", r"require (\d+) edits to fail"),
    "server_runtime_faults": ("online/server/REPORT.md", r"and (\d+) runtime faults to be seen"),
    "boss_fighters": ("online/server/REPORT.md", r"admits at most (\d+) fighters"),
    "refresh_token_days": ("online/server/REPORT.md", r"until it expires, (\d+) days by default"),
    "ranking_seconds": ("online/server/REPORT.md", r"on the first request after\s+(\d+) seconds"),
    "guild_bonus_seconds": ("realm/online/shared/tax/CONTRACT.md", r"caches each player's bonuses for up to (\d+) seconds"),
    "attribute_limit": ("realm/online/parts/hero/CONTRACT.md", r"or (\d+) allocated plus unspent attribute"),
    "storm_players": ("online/server/REPORT.md", r"used (\d+) players and seed"),
    "storm_failed_requests": ("online/server/REPORT.md", r"expedition reads in ([\d,]+) attempts"),
    "storm_requests": ("online/server/REPORT.md", r"In those runs \d+ players made ([\d,]+) requests"),
    "storm_requests_many": ("online/server/REPORT.md", r"\(slowest [\d.]+ s\), \d+ players made ([\d,]+) requests"),
    "storm_players_many": ("realm/online/trial/STORM.md", r"each (\d+)-player run abandoned 100"),
    "storm_busy_explorations": ("realm/online/trial/STORM.md", r"(\d+) exploration and \d+ roulette bet requests"),
    "storm_busy_bets": ("realm/online/trial/STORM.md", r"exploration and (\d+) roulette bet requests"),
    "boss_round_fighters": ("realm/online/HOSTING.md", r"Boss round, (\d+) fighters \|[^\n]*\n\| Boss round, 64 fighters \|"),
    "boss_round_waits": ("realm/online/HOSTING.md", r"Boss round, 40 fighters \| (\d+) \|"),
    "explore_statements": ("realm/online/trial/STATEMENTS.md", r"\| explore \| (\d+) \|"),
    "explore_waits": ("realm/online/trial/STATEMENTS.md", r"\| explore \| \d+ \| (\d+) \|"),
    "small_machine_mb": ("realm/online/HOSTING.md", r"\| Half a processor, (\d+) MB"),
    "larger_machine_gb": ("realm/online/HOSTING.md", r"\| One processor, (\d+) GB"),
    "waiting_limit": ("online/reference/measurements/README.md", r"workers are busy and (\d+) requests are already waiting"),
    "waiting_limit_server": ("online/reference/measurements/README.md", r"and ([\d,]+) actions that wait for a worker"),
    "proof_threads": ("scripts/verify-server.sh", r"One proof can use (\d+) threads"),
    "proof_gib": ("scripts/verify-server.sh", r"threads and (\d+) GiB"),
    "replay_steps": ("online/reference/README.md", r"exactly on [\d,]+\s+of ([\d,]+) steps"),
    "replay_steps_equal": ("online/reference/README.md", r"exactly on ([\d,]+)\s+of [\d,]+ steps"),
}
TOTAL = re.compile(r"^\s*#\[total\]", re.M)


def lines(path: Path) -> int:
    return len(path.read_text(encoding="utf-8").splitlines())


def tree_lines(folder: Path, pattern: str) -> int:
    return sum(lines(p) for p in sorted(folder.glob(pattern)))


def without_tests(text: str) -> tuple[str, int]:
    """A source file without its test items, and the number of lines these items have."""
    source, code, at = text.splitlines(), [], 0
    while at < len(source):
        if source[at].strip() not in ("#[cfg(test)]", "#[test]"):
            code.append(source[at])
            at += 1
            continue
        indent = source[at][:source[at].index("#")]
        at += 1
        while source[at].strip().startswith("#["):
            at += 1
        if not source[at].rstrip().endswith((";", "}")):  # The item has a body of several lines.
            while source[at] != indent + "}":
                at += 1
        at += 1
    return "\n".join(code), len(source) - len(code)


def crate(folder: Path) -> dict:
    """Size and clause counts of one Rattle package."""
    sources = sorted((folder / "src").rglob("*.rt"))
    code = [p for p in sources if not p.name.endswith("tests.rt") and p.parent.name != "tests"]
    parts = [without_tests(p.read_text(encoding="utf-8")) for p in code]
    text = [part for part, _ in parts]
    return {
        "path": folder.relative_to(ROOT).as_posix(),
        "clauses": sum(len(CLAUSE.findall(t)) for t in text),
        "total_functions": sum(len(TOTAL.findall(t)) for t in text),
        "files": len(code),
        "code_lines": sum(len(t.splitlines()) for t in text),
        "largest_file_lines": max(len(t.splitlines()) for t in text),
        "test_lines": sum(tests for _, tests in parts) + sum(lines(p) for p in sources if p not in code),
        "spec_lines": tree_lines(folder, "specs/*.antt"),
        "proof_lines": tree_lines(folder, "proofs/*.antt"),
        # One line only names the automatic proof method. Facts about loops have a file of their own.
        "hand_proofs": any(lines(p) > 1 for p in folder.glob("proofs/*.antt") if p.name != "Invariants.antt"),
        "loop_facts": (folder / "proofs" / "Invariants.antt").exists(),
    }


def needed_by(program: Path) -> set[Path]:
    """Every folder under realm/ that the build file of a program needs, directly or through another package."""
    found, waiting = set(), [program]
    while waiting:
        folder = waiting.pop()
        if folder not in found:
            found.add(folder)
            named = re.findall(r'"//(realm/[\w/]+):', (folder / "BUILD.bazel").read_text(encoding="utf-8"))
            waiting += [ROOT / name for name in named]
    return found


def crates() -> dict[str, list[dict]]:
    """Packages by group: the application, what it uses, the online server, its bot and its libraries, and older studies."""
    groups: dict[str, list[dict]] = {"application": [], "game": [], "online": [], "server": [], "bot": [], "engine": []}
    game = ROOT / "realm" / "app"
    used = needed_by(game)
    for lib in sorted([*ROOT.glob("realm/*/src"), *ROOT.glob("realm/*/*/src")]):
        folder = lib.parent
        if folder.name == "probe" or SERVER in folder.parents:  # A probe only runs a package for a comparison.
            continue
        if any(lib.glob("*.rt")):
            groups["application" if folder == game else "game" if folder in used else "online"].append(crate(folder))
    for lib in sorted(SERVER.glob("**/src")):  # Programs for trials are no part of the server.
        if any(lib.glob("*.rt")) and not {"probe", "trials"} & set(lib.relative_to(SERVER).parts):
            groups["bot" if SERVER / "bot" in lib.parents else "server"].append(crate(lib.parent))
    for lib in sorted(ROOT.glob("*/src/lib.rt")):
        groups["engine"].append(crate(lib.parent.parent))
    if (ROOT / "src" / "lib.rt").exists():
        groups["engine"].append(crate(ROOT))
    return groups


def total(rows: list[dict], key: str) -> int:
    return sum(row[key] for row in rows)


def count(value) -> int | None:
    if isinstance(value, dict):
        return sum(value.values())
    return value


# Launches of the program, not requests to a running one.
STARTS = {"idle_start", "start", "plain_start", "round", "payment", "week", "merge"}
SIZES = ("fighters", "players", "members", "days", "rounds")


def samples(record: dict) -> tuple[dict[str, list[int]], dict[str, list[int]]]:
    """Durations of every kind of request, and of every kind of program start."""
    requests: dict[str, list[int]] = {}
    starts: dict[str, list[int]] = {}
    for process in record.get("processes", []):
        for sample in process["samples_ns"]:
            for name, value in sample.items():
                if name != "cycle" and isinstance(value, (int, float)):
                    requests.setdefault(name, []).append(value)
    groups = [("", record)]
    if isinstance(record.get("journeys"), dict):
        groups.append(("", record["journeys"]))
    for part, label in (("sizes", ""), ("away", ""), ("fights", ""), ("ends", "end after ")):
        for size in record.get(part, []):
            unit = next(u for u in SIZES if u in size)
            groups.append((f", {label}{size[unit]} {unit}", size))
    for label, group in groups:
        for name, values in group.get("samples_ns", {}).items():
            (starts if name in STARTS else requests)[name + label] = values
    # A field that never reaches a microsecond is a label such as a node number, not a duration.
    return {name: values for name, values in requests.items() if max(values) >= 1000}, starts


def timing(path: Path) -> dict:
    """Median over all measured requests of each operation, in milliseconds."""
    if not path.exists():
        return {}
    record = json.loads(path.read_text(encoding="utf-8"))
    requests, starts = samples(record)
    medians = {name: statistics.median(values) / 1e6 for name, values in requests.items()}
    peaks = [p["peak_kib"] for p in record.get("processes", [])]
    return {
        "requests": sum(len(v) for v in requests.values()),
        "fastest_ms": round(min(medians.values()), 3),
        "slowest_ms": round(max(medians.values()), 3),
        "server_peak_kib": round(statistics.median(peaks)) if peaks else None,
        "starts_ms": {name: round(statistics.median(v) / 1e6, 2) for name, v in starts.items()},
    }


def release(folder: Path) -> dict:
    record = json.loads((folder / "build.json").read_text(encoding="utf-8"))
    builds = record.get("successful_builds") or [
        b for b in record.get("builds", []) if b.get("outcome") == "passed"
    ]
    check = record.get("verification") or record.get("full_verification") or {}
    area = folder.parent.name
    return {
        "area": "first campaign" if area == "realm" else area,
        "report": (folder / "REPORT.md").relative_to(ROOT).as_posix(),
        "native_tests": count(record["native_tests"]),
        "app_tests": record.get("app_tests"),
        "faults": record.get("added_faults"),
        "witnesses": record.get("added_witnesses"),
        "binary_bytes": record["binary_bytes"],
        "sources": record.get("source_count") or len(record.get("source_sha256", {})),
        "builds": len(builds),
        "longest_build_s": max((b["wall_s"] for b in builds), default=None),
        "build_peak_kib": max((b["peak_kib"] for b in builds), default=None),
        "check_wall_s": check.get("first_wall_s", check.get("wall_s")),
        "check_summed_s": check.get("total_s"),
        "check_faults_refused": check.get("faults_refused", check.get("rejected_faults")),
        "check_parts": check.get("parts"),
        **timing(folder / "timing.json"),
    }


# The record of the wiki counts the new faults of its whole release, and these areas came with it.
COUNTED_WITH_THE_WIKI = {"seasons", "rematches"}


def releases() -> list[dict]:
    folders = sorted(ROOT.glob("realm/*/results")) + [ROOT / "realm" / "results"]
    rows = [release(f) for f in folders if (f / "build.json").exists()]
    # Every release reruns all earlier native tests, so the cumulative count orders them.
    return sorted(rows, key=lambda r: (r["native_tests"], r["binary_bytes"]))


def number(text: str) -> int | float:
    value = float(text.replace(",", ""))
    return int(value) if value.is_integer() else value


def stated(text: str, pattern: str) -> list[int | float]:
    return [number(n) for n in re.findall(pattern, text)]


def report_disagreements() -> list[str]:
    """Counts and sizes that a release report states but its own record does not hold."""
    bad = []
    for row in releases():
        text = (ROOT / row["report"]).read_text(encoding="utf-8")
        checks = {
            "native tests": (stated(text, r"\b(\d[\d,]*)(?: native)? tests\b"), row["native_tests"], True),
            "application tests": (stated(text, r"([\d,]+) application tests"), row["app_tests"], False),
            "executable bytes": (stated(text, r"([\d,]{6,})[- ]byte"), row["binary_bytes"], True),
        }
        for name, (found, recorded, required) in checks.items():
            if (found or required) and recorded not in found:
                bad.append(f"{row['area']}: {name} in the report {found}, in the record {recorded}")
    return bad


def last_server_release() -> dict:
    """The saved figures while the server's report is a draft. Until its check has passed the pages keep what the last report said."""
    draft = "\n**Draft." in (ROOT / SERVER_REPORT).read_text(encoding="utf-8")
    return json.loads(FIGURES.read_text(encoding="utf-8")) if draft else {}


def cited() -> dict:
    """The numbers of CITED, read again from their pages."""
    found, kept = {}, last_server_release()
    for name, (page, pattern) in CITED.items():
        if kept and page == SERVER_REPORT:
            found[name] = kept[name]
            continue
        values = set(stated((ROOT / page).read_text(encoding="utf-8"), pattern))
        if len(values) != 1:
            raise ValueError(f"{page} no longer gives one number for {name}: {sorted(values)}")
        found[name] = values.pop()
    return {**found,
            "early_check_s_low": round(found["early_check_s_low"]),
            "early_check_s_high": round(found["early_check_s_high"]),
            "build_minutes": round(found["build_seconds"] / 60),
            "program_mib": round(found["program_bytes"] / 2**20, 1),
            "later_comparisons": found["later_rattle_beats_node"] + found["later_node_beats_rattle"]}


def areas() -> dict:
    """Screen areas that a recorded release made playable. An unfinished release does not count yet."""
    page = (ROOT / "realm" / "PROGRESS.md").read_text(encoding="utf-8")
    playable, missing = page.split("## What is still missing on these screens", 1)
    known = int(re.search(r"\*\*all (\d+) areas\*\*", playable)[1])
    rows = dict(re.findall(r"^\| `(\w+)` \|(.*)$", playable, re.M))
    recorded = {area for area, row in rows.items() if any(
        (ROOT / "realm" / folder / "build.json").exists() for folder in re.findall(r"\]\(((?:\w+/)?results)/", row))}
    if len(rows) != known or len(recorded) != known:
        raise ValueError(f"realm/PROGRESS.md lists {len(rows)} areas, {len(recorded)} of them with a record, but states all {known}")
    unfinished = re.findall(r"^\| `(\w+)` \|", missing, re.M)
    reports = sorted(ROOT.glob("realm/*/results/REPORT.md"))
    return {
        "areas": known,
        "areas_unfinished": sorted(unfinished),
        "areas_without_record": [p.parent.parent.name for p in reports if not (p.parent / "build.json").exists()],
    }


def bosses() -> dict:
    """What the world boss tests recorded about stops, damaged files and starts."""
    folder = ROOT / "realm" / "encounters" / "results"
    games = json.loads((folder / "boss_restart.json").read_text(encoding="utf-8"))
    stress = json.loads((folder / "boss_stress.json").read_text(encoding="utf-8"))
    times = json.loads((folder / "timing.json").read_text(encoding="utf-8"))
    starts = {size["fighters"]: statistics.median(size["samples_ns"]["round"]) / 1e6 for size in times["sizes"]}
    return {
        "boss_start_ms_one": round(starts[1], 1),
        "boss_start_ms_most": round(starts[max(starts)], 1),
        "boss_most_fighters": max(starts),
        "boss_stops": games["interruptions"],
        "boss_damaged_sets": sum(games["refused"].values()),
        "boss_kills": stress["kills_between_files"],
        "boss_players_at_once": stress["fighters"],
    }


def findings() -> dict:
    """How many findings each part of ORIGINAL.md lists."""
    parts = re.split(r"^## \d\. ", (HERE / "ORIGINAL.md").read_text(encoding="utf-8"), flags=re.M)[1:]
    counts = [len(re.findall(r"^\| \d+ \|", part, re.M)) for part in parts]
    return {"findings": sum(counts), **dict(zip(("mistakes", "surprises", "text_differences"), counts, strict=True))}


def original() -> dict:
    """What findings/effects.mjs measured and counted in the original game."""
    record = json.loads((HERE / "effects.json").read_text(encoding="utf-8"))
    rows, bonuses = list(record["effects"].values()), record["bonuses"]
    in_boss = [r["boss"] for r in rows if "boss" in r]
    idle = [r["single"] for r in rows if not r["group"]]
    lost = record["missing_potion"]["health_lost_in_one_group_round"]
    return {
        "effect_fights": record["fights"],
        "effects_in_group": len(rows),
        "effects_idle_group": len(idle),
        "effects_in_boss": len(in_boss),
        "effects_idle_boss": in_boss.count(0),
        "idle_single_low": min(idle),
        "idle_single_high": max(idle),
        "lost_defend": lost["defend"],
        "lost_fallback": lost["defend_after_missing_potion"],
        "talents": bonuses["talents"],
        "passive_talents": bonuses["passive_talents"],
        "event_templates": bonuses["event_templates"],
        "drop_rate_events": bonuses["drop_rate_templates"],
        "new_account_turns": record["turns"]["new_account"],
        "free_turn_limit": record["turns"]["free_limit"],
    }


def rankings() -> dict:
    """How long the ranking pages and a new week took in the trials of the server."""
    if kept := last_server_release():
        return {name: kept[name] for name in ("ranking_characters_small", "ranking_ms_small", "ranking_characters_large", "ranking_ms_large",
                                              "ranking_week_s", "ranking_week_characters")}
    scale = json.loads((ROOT / "online/server/results/trials.json").read_text(encoding="utf-8"))["result"]["scale"]
    small, *_, large = (row for row in scale if row["mode"] == "pages")
    weekly = next(row for row in scale if row["mode"] == "weekly")
    return {
        "ranking_characters_small": small["characters"],
        "ranking_ms_small": small["summary_ms"][0],
        "ranking_characters_large": large["characters"],
        "ranking_ms_large": large["summary_ms"][0],
        "ranking_week_s": max(weekly["weekly_seconds"]),
        "ranking_week_characters": weekly["characters"],
    }


def server(game: list[dict], own: list[dict]) -> dict:
    """The online server: its packages, the rules it calls, its checks and the code of others in it."""
    bare = [c for c in own if not c["clauses"]]
    dialect = [c for c in own if "dialect(Rust)" in "".join(
        p.read_text(encoding="utf-8") for p in (ROOT / c["path"] / "src").glob("*.rt") if p.stem in ("lib", "main"))]
    needed = {p.relative_to(ROOT).as_posix() for p in needed_by(SERVER / "app")}
    rules = [c for c in game if c["path"] in needed]
    # Without our own file beside them.
    foreign = [p for p in sorted((ROOT / "realm" / "foreign").rglob("*.rs")) if p.name != "batch.rs"]
    records = ROOT / "online" / "server"
    named = json.loads((records / "differences.json").read_text(encoding="utf-8"))
    website = json.loads((records / "results" / "website-sample.json").read_text(encoding="utf-8"))["chapters"].values()
    cases = [p.stem for p in (ROOT / "online" / "reference" / "cases").glob("*.mjs")]
    return {
        "server_crates": len(own),
        "server_clauses": total(own, "clauses"),
        "server_code_lines": total(own, "code_lines"),
        "server_test_lines": total(own, "test_lines"),
        "server_spec_lines": total(own, "spec_lines"),
        "server_proof_lines": total(own, "proof_lines"),
        "server_bare_crates": len(bare),
        "server_bare_lines": total(bare, "code_lines"),
        "server_unproved_lines": total(dialect, "code_lines"),
        "server_rule_crates": len(rules),
        "server_rule_clauses": total(rules, "clauses"),
        "server_driver_lines": tree_lines(SERVER, "*/*.py") + tree_lines(records, "*.py"),
        "server_trial_lines": sum(crate(p.parent)["code_lines"] for p in SERVER.glob("**/src") if "trials" in p.relative_to(SERVER).parts),
        "server_waits": sum("TURN_STATE_CHANGED" in step["reason"] for step in named),
        "walks_published": sum(name.startswith("walk-") for name in cases),
        "found_suites": sum(name.startswith("found-") for name in cases),
        "website_steps": sum(chapter["steps"] for chapter in website),
        "website_checks": sum(chapter["checks"] for chapter in website),
        **rankings(),
        "foreign_files": len(foreign),
        "foreign_lines": sum(lines(p) for p in foreign),
    }


NAMES = {"PocketRealm before": "before", "PocketRealm": "typescript", "Rattle": "server"}  # What online/speed and the figures call the servers.
EXPLORE = "POST /api/v1/exploration/start"


def people() -> dict:
    """The largest crowd that each server bore in both runs, what the newer three needed for the same crowd on half a
    processor, and how quick the original is on Alpine and on Ubuntu."""
    runs = {size: timings.collect([timings.ROOT / "people" / f"{size}-{run}" for run in (1, 2)], "people")[1]["original"]
            for size in ("half", "one", "whole", "alpine")}
    data = {"people_open_end": [], "people_only_refused": []}
    for size in speed.SIZES:
        newer = {who: speed.crowds(size, name) for name, who in NAMES.items()}
        for who, reports in {"original": runs[size], **newer}.items():
            data[f"people_{who}_{size}"], open_end = timings.highest(reports)
            data["people_open_end"] += [f"{who}_{size}"] * open_end
            if not open_end:  # The true limit lies below the next larger crowd that was tried.
                data[f"people_failed_{who}_{size}"] = min(n for n, _ in reports if n > data[f"people_{who}_{size}"])
        codes = {code for (n, _), report in runs[size].items() if n == data[f"people_failed_original_{size}"]
                 for code in report["trials"][0]["statuses"]}
        data["people_only_refused"] += [size] * (codes == {"200", "503:ACTIVITY_BUSY"})
    data["alpine_people"], = {n for n, _ in runs["alpine"]}
    for place, size in (("alpine", "alpine"), ("ubuntu", "whole")):
        reports = [report for (n, _), report in runs[size].items() if n == data["alpine_people"]]
        assert len(reports) == 2 and not any("broken" in report for report in reports), \
            f"the original broke down on {place}, so the page needs another sentence"
        data[f"{place}_ms"] = round(max(report["trials"][0]["p95Ms"] for report in reports))
        data[f"{place}_failed_percent"] = round(max(failed(report["trials"][0]) for report in reports))
    data |= {"crowd_people": speed.common("half"), "explore_room_people": 1200}
    for name, who in NAMES.items():
        trials = speed.trials(speed.crowds("half", name), data["crowd_people"])
        uses = [speed.own(trial) for trial in trials]
        data[f"crowd_ms_{who}"] = round(max(trial["p50Ms"] for trial in trials), 1)
        data[f"crowd_cpu_{who}"] = round(max(100 * sum(use["cpuMs"] for use in part) / trial["useMs"] for trial, part in zip(trials, uses)))
        data[f"crowd_mib_{who}"] = round(max(sum(use["memoryMiB"] for use in part) for part in uses))
        for share, key in (("half", "p50Ms"), ("most", "p95Ms")):
            data[f"explore_{share}_ms_{who}"] = round(max(trial["byRoute"][EXPLORE][key] for trial in trials))
        roomy = speed.trials(speed.crowds("one", name), data["explore_room_people"])
        data[f"explore_room_ms_{who}"] = round(max(trial["byRoute"][EXPLORE]["p95Ms"] for trial in roomy))
    return data


def failed(result: dict) -> float:
    """The share of the requests that got no answer with 200, in percent."""
    return 100 * (1 - result["successes"] / result["requests"])


def hurry() -> dict:
    """What the largest crowd got whose players never pause. There the Rattle server is not always the quicker one."""
    data = {"hurry_typical_later": []}
    for storage in ("memory", "disk"):
        servers = {who: speed.hurry(storage)[name] for name, who in NAMES.items()}
        theirs, own = (servers[who][max(servers[who])] for who in ("typescript", "server"))
        assert theirs["players"] == own["players"], "both servers need the same crowd"
        data[f"hurry_routes_slower_{storage}"] = sum(own["routes"][route] > ms for route, ms in theirs["routes"].items())
        data["hurry_typical_later"] += [f"{storage}_{players}" for players, report in servers["server"].items()
                                        if report["combined"]["p50Ms"] >= servers["typescript"][players]["combined"]["p50Ms"]]
    # The page gives the other results for the data on disk.
    data |= {"hurry_players": own["players"], "hurry_routes": len(own["routes"]), "explore_players": 100}
    for who, reports in servers.items():
        largest = reports[own["players"]]["combined"]
        data[f"hurry_ms_{who}"] = round(largest["p50Ms"])
        data[f"hurry_answers_s_{who}"] = round(largest["successesPerSec"])
        data[f"hurry_failed_{who}"] = largest["requests"] - largest["successes"]
        data[f"explore_ms_{who}"] = round(reports[data["explore_players"]]["routes"][EXPLORE])
    return data


def compute() -> dict:
    groups, rows = crates(), releases()
    first, last = rows[0], rows[-1]
    game, app, online, engine = (groups[key] for key in ("game", "application", "online", "engine"))
    own, bot = groups["server"], groups["bot"]
    bare = [c for c in game if not c["clauses"]]
    by_hand = [c for c in game if c["clauses"] and c["hand_proofs"]]
    loops = [c for c in game if c["clauses"] and c["loop_facts"] and not c["hand_proofs"]]
    with_faults = [r for r in rows if r["faults"] is not None and r["area"] not in COUNTED_WITH_THE_WIKI]
    checked = [r for r in rows if r["check_wall_s"]]
    unsplit = max((r for r in checked if not r["check_summed_s"]), key=lambda r: r["check_wall_s"])
    timed = [r for r in rows if "slowest_ms" in r]
    fast = [r["fastest_ms"] for r in rows if "fastest_ms" in r]
    measured_peaks = [r for r in rows if r.get("server_peak_kib")]

    def programs(rows):
        """Areas released together share one executable."""
        return len({(r["native_tests"], r["binary_bytes"]) for r in rows})

    return {
        "releases": programs(rows),
        "release_reports": len(rows),
        "native_tests_first": first["native_tests"],
        "native_tests_last": last["native_tests"],
        "app_tests_last": last["app_tests"],
        "binary_kib_first": round(first["binary_bytes"] / 1024),
        "binary_kib_last": round(last["binary_bytes"] / 1024),
        "binary_growth": round(last["binary_bytes"] / first["binary_bytes"], 1),
        "sources_last": last["sources"],
        "releases_with_fault_counts": programs(with_faults),
        "faults_added": sum(r["faults"] for r in with_faults),
        "witnesses_added": sum(r["witnesses"] or 0 for r in with_faults),
        "faults_refused_last": last["check_faults_refused"],
        "check_minutes_first": round(checked[0]["check_wall_s"] / 60),
        "check_minutes_longest": round(unsplit["check_wall_s"] / 60),
        "check_longest_release": unsplit["area"],
        "check_minutes_last": round(last["check_wall_s"] / 60),
        "check_summed_minutes_last": round(last["check_summed_s"] / 60),
        "check_parts_last": last["check_parts"],
        "build_s_first": round(first["longest_build_s"]),
        "build_s_last": round(last["longest_build_s"]),
        "sources_first": first["sources"],
        "build_peak_gib_first": round(first["build_peak_kib"] / 2**20, 1),
        "build_peak_gib_last": round(last["build_peak_kib"] / 2**20, 1),
        "slowest_request_ms_high": round(max(r["slowest_ms"] for r in timed), 1),
        "slowest_request_release": max(timed, key=lambda r: r["slowest_ms"])["area"],
        "slowest_request_ms_median": round(statistics.median(r["slowest_ms"] for r in timed), 1),
        "fastest_request_ms_low": round(min(fast), 2),
        "server_peak_kib_first": first.get("server_peak_kib"),
        "server_peak_kib_last": measured_peaks[-1]["server_peak_kib"],
        "server_peak_last_release": measured_peaks[-1]["area"],
        "game_crates": len(game),
        "game_crates_without_clauses": sorted(c["path"] for c in bare),
        "packages_with_clauses": len(game) - len(bare),
        "packages_with_hand_proofs": len(by_hand),
        "packages_with_loop_facts": len(loops),
        "packages_proved_alone": len(game) - len(bare) - len(by_hand) - len(loops),
        "game_clauses": total(game, "clauses"),
        "game_total_functions": total(game, "total_functions"),
        "game_code_lines": total(game, "code_lines"),
        "game_spec_lines": total(game, "spec_lines"),
        "game_proof_lines": total(game, "proof_lines"),
        "game_test_lines": total(game, "test_lines"),
        "app_crates": len(app),
        "app_files": total(app, "files"),
        "app_spec_lines": total(app, "spec_lines"),
        "app_code_lines": total(app, "code_lines"),
        "app_clauses": total(app, "clauses"),
        "app_proof_lines": total(app, "proof_lines"),
        "app_test_lines": total(app, "test_lines"),
        "largest_app_file_lines": max(c["largest_file_lines"] for c in app),
        "native_test_lines": total(game + app, "test_lines"),
        "online_crates": len(online),
        "online_clauses": total(online, "clauses"),
        "online_code_lines": total(online, "code_lines"),
        "online_spec_lines": total(online, "spec_lines"),
        "online_proof_lines": total(online, "proof_lines"),
        "online_test_lines": total(online, "test_lines"),
        "bot_crates": len(bot),
        "bot_clauses": total(bot, "clauses"),
        "bot_code_lines": total(bot, "code_lines"),
        "bot_spec_lines": total(bot, "spec_lines"),
        "bot_proof_lines": total(bot, "proof_lines"),
        "bot_test_lines": total(bot, "test_lines"),
        "engine_crates": len(engine),
        "engine_clauses": total(engine, "clauses"),
        "engine_code_lines": total(engine, "code_lines"),
        "engine_spec_lines": total(engine, "spec_lines"),
        "engine_proof_lines": total(engine, "proof_lines"),
        "engine_test_lines": total(engine, "test_lines"),
        "all_clauses": total(game + app + online + own + bot + engine, "clauses"),
        "driver_lines": tree_lines(ROOT / "realm" / "checks", "*.py")
        + tree_lines(ROOT / "realm" / "checks", "*.mjs"),
        **server(game, own),
        **people(),
        **hurry(),
        **cited(),
        **areas(),
        **bosses(),
        **findings(),
        **original(),
        "crates": groups,
        "rows": rows,
    }


def cell(value, digits: int = 0) -> str:
    if value is None:
        return "–"
    if isinstance(value, float) and digits:
        return f"{value:,.{digits}f}"
    return f"{round(value):,}" if isinstance(value, (int, float)) else str(value)


def areas_page(data: dict) -> str:
    out = [
        "# Appendix A: every release and every package, from the records",
        "",
        "Generated by `python3 -B findings/figures.py --write`. Do not edit by hand. "
        "Back to the [overall report](README.md).",
        "",
        "## Releases",
        "",
        "One row per `build.json`, ordered by the cumulative number of native tests. "
        "Tests, sources and executable size are totals for the whole game at that release. "
        "Faults and witnesses are the ones that release added; early records name them differently and show a dash. "
        "The row of the wiki counts the faults of its whole release, those of seasons and rematches included, "
        "so the overall report does not add these two again. "
        "The build columns give the longest recorded successful build command and the highest peak memory of any. "
        "Full check is the wall time of the first complete run of the whole verification script, and the faults it refused in total. "
        "Fastest and slowest are the medians of the quickest and the slowest kind of request in that release's timing run.",
        "",
        "| Release | Native tests | App tests | Faults | Witnesses | Sources | Executable KiB | Longest build s | Build peak GiB | Full check s | Faults refused | Fastest ms | Slowest ms | Server peak KiB |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for r in data["rows"]:
        out.append(
            f"| [{r['area']}](../{r['report']}) | {cell(r['native_tests'])} | {cell(r['app_tests'])} | "
            f"{cell(r['faults'])} | {cell(r['witnesses'])} | {cell(r['sources'])} | "
            f"{cell(r['binary_bytes'] / 1024)} | {cell(r['longest_build_s'])} | "
            f"{cell(r['build_peak_kib'] / 2**20, 1)} | {cell(r['check_wall_s'])} | {cell(r['check_faults_refused'])} | "
            f"{cell(r.get('fastest_ms'), 2)} | {cell(r.get('slowest_ms'), 2)} | {cell(r.get('server_peak_kib'))} |"
        )
    out += [
        "",
        "These areas came with the last release of the table. They have a report and no build record of their own: "
        + ", ".join(f"[{area}](../realm/{area}/results/REPORT.md)" for area in data["areas_without_record"]) + ".",
    ]
    titles = {
        "game": "Game packages under `realm/`",
        "application": "The application",
        "online": "Libraries of the online server under `realm/`, not used by the local game",
        "server": "The online server under `realm/online`",
        "bot": "The Discord bot under `realm/online/bot`",
        "engine": "Engine studies at the repository root",
    }
    for key, title in titles.items():
        out += ["", f"## {title}", ""]
        if key == "game":
            out += ["In all of these tables a clause is one `ensures` statement outside of tests. Lines are physical lines. "
                    "Tests inside a source file count as test lines.", ""]
        out += [
            "| Package | Clauses | Total functions | Code lines | Rule lines | Proof lines | Test lines |",
            "|---|---:|---:|---:|---:|---:|---:|",
        ]
        for c in data["crates"][key]:
            out.append(
                f"| `{c['path']}` | {c['clauses']} | {c['total_functions']} | {c['code_lines']:,} | "
                f"{c['spec_lines']:,} | {c['proof_lines']:,} | {c['test_lines']:,} |"
            )
    return "\n".join(out) + "\n"


def fill(text: str, data: dict) -> str:
    """Put the computed figure in front of every marker such as <!--=releases-->."""
    return MARKED.sub(lambda m: f"{data[m[1]]:,}<!--={m[1]}-->", text)


def unmarked(text: str) -> list[str]:
    """Numbers in a page that name no record.

    Headings, code, link targets and the numbers of steps do not count. A line with
    a link into the pinned original takes its numbers from the code behind that link.
    Numbers written as words are not found.
    """
    found, fenced = [], False
    for line in text.splitlines():
        if line.startswith("```"):
            fenced = not fenced
        elif not (fenced or line.startswith("#") or PINNED in line):
            for skip in (MARKED, re.compile(r"`[^`]*`"), re.compile(r"\]\([^)]*\)"), re.compile(r"^\d+\. ")):
                line = skip.sub(" ", line)
            found += re.findall(r"\d[\d,.]*", line)
    return found


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--write", action="store_true", help="rebuild figures.json, AREAS.md and the numbers in the pages")
    args = parser.parse_args()
    data = compute()
    outputs = {
        FIGURES: json.dumps({k: v for k, v in data.items() if k not in ("crates", "rows")}, indent=2) + "\n",
        AREAS: areas_page(data),
    }
    for page in sorted(HERE.glob("*.md")):
        if page != AREAS:
            outputs[page] = fill(page.read_text(encoding="utf-8"), data)
    stale = []
    for path, text in outputs.items():
        if args.write:
            path.write_text(text, encoding="utf-8", newline="\n")
        elif not path.exists() or path.read_text(encoding="utf-8") != text:
            stale.append(path.name)
    if stale:
        print("Stale: " + ", ".join(stale) + ". Run python3 -B findings/figures.py --write", file=sys.stderr)
        return 1
    print(f"{data['releases']} releases, {data['all_clauses']} clauses, figures agree with the records")
    return 0


if __name__ == "__main__":
    sys.exit(main())
