"""Inputs to the release checks, shared by the runner and the reader."""
import ast
import gzip
import hashlib
import json
import os
import re
from pathlib import Path
import sys

if __package__:
    from . import bot_replay
else:
    import bot_replay

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
REALM = ROOT / "realm"
REFERENCE = Path(os.environ.get("SERVER_REFERENCE", ROOT / "online/reference")).resolve()
ARCHIVES = REFERENCE / "recordings"
LATER = REFERENCE / "later"
RESULTS = HERE / "results"
STEPS = ("sources", "prove", "compare", "trials", "replay", "bot", "faults")
# The logs of these begin with the image of PostgreSQL and the program digests in this order.
WITH_POSTGRES = ("trials", "replay", "bot", "faults")
PROGRAMS = {"online": "app", "standstill": "app", "discordbot": "bot", "botstandstill": "bot"}
SERVICES = ("pay-", "push-", "discord-")
sys.path.insert(0, str(REALM / "online/compare"))
sys.path.append(str(REALM / "checks"))
import named
import foreign


def read(path):
    return named.decode(path.read_text(encoding="utf8"))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def fingerprint(files):
    total = hashlib.sha256()
    for name, path in sorted(files):
        total.update(f"{name} {digest(path)}\n".encode())
    return total.hexdigest()


SERVER_TREES = ("online", "storage", "foreign")
PROBES = ("api", "friends", "mail", "pvp")
CHECK_FILES = (
    "foreign.py", "api_routes.txt", "api_boundaries.mjs", "api_schemas.mjs", "live_compare.mjs",
    "friend-reference.mjs", "mail-reference.mjs", "pvp-reference.mjs", "tactics-reference.mjs", "vex-reference.mjs",
    "smith-reference.mjs", "outfit-reference.mjs", "styles-gear.mjs", "working-gear.mjs", "relics-reference.mjs",
)


def packages():
    """Follow all local labels in the packages built by verify-server.sh, including tests."""
    pending = [p.parent for tree in SERVER_TREES for p in (REALM / tree).rglob("BUILD.bazel")]
    pending.extend(REALM / name / "probe" for name in PROBES)
    seen = set()
    while pending:
        folder = pending.pop()
        build = folder / "BUILD.bazel"
        if folder in seen or not build.is_file():
            continue
        seen.add(folder)
        for name in re.findall(r"""['"]//([\w./-]*)(?::[^'"]*)?['"]""", build.read_text(encoding="utf8")):
            if name.startswith("/") or ".." in name.split("/"):
                raise ValueError(f"invalid package in {build}")
            pending.append(ROOT / name)
    return seen


def rule_files():
    trees = {("realm", name) for name in SERVER_TREES}
    for folder in packages():
        if folder == ROOT:
            for pattern in ("src/*.rt", "specs/*.antt", "proofs/*.antt"):
                yield from ROOT.glob(pattern)
        elif folder.relative_to(ROOT).parts[:2] not in trees:
            # A child package is reached only through its own label.
            for directory, children, names in os.walk(folder):
                here = Path(directory)
                children[:] = [child for child in children if not (here / child / "BUILD.bazel").is_file()]
                for name in names:
                    if name.endswith((".rt", ".antt", ".bazel", ".bzl", ".rs")):
                        yield here / name


def inputs():
    # The hosting guide puts the finished program, the CA bundle of the machine and the notices into the checkout.
    made = {HERE / "REPORT.md", *(REALM / "online/hosting" / name for name in ("online", "ca-certificates.crt", "notices.txt"))}
    # No step reads the measured speed. What check.py and the tests need from a text they read again for each change.
    apart = {RESULTS, REFERENCE / "measurements"}
    files = []
    for tree in (*(REALM / name for name in SERVER_TREES), REFERENCE, ROOT / "online/bot",
                 ROOT / "online/postgres", ROOT / "online/original_tests", HERE):
        prefix = tree.relative_to(ROOT).as_posix() if tree.parent == REALM else tree.name
        for path in tree.rglob("*"):
            if path.is_file() and path.suffix not in {".pyc", ".md"} and path not in made and not apart.intersection(path.parents):
                files.append((prefix + "/" + path.relative_to(tree).as_posix(), path))
    for name in (*CHECK_FILES, *(f"{file}.mjs" for file in COMPARE)):
        path = REALM / "checks" / name
        if path.is_file():
            files.append((path.relative_to(ROOT).as_posix(), path))
    for file, (area, *_) in COMPARE.items():
        if area in {"mail", "pvp", "friends"}:
            path = REALM / area / "results" / f"{file}.json"
            if path.is_file():
                files.append((path.relative_to(ROOT).as_posix(), path))
    for path in (*rule_files(), ROOT / "scripts/verify-server.sh", ROOT / "scripts/common.sh", ROOT / "MODULE.bazel",
                 ROOT / "BUILD.bazel", ROOT / ".bazelversion", ROOT / ".bazelignore",
                 ROOT / "online/__init__.py", ROOT / "online/sandbox.py",
                 ROOT / "inventory/pinned.mjs", ROOT / "evidence/sources.py"):
        files.append((path.relative_to(ROOT).as_posix(), path))
    return fingerprint(files)


def callers(readme=None):
    """Match the table to direct BUILD dependencies and the files that use them."""
    online = REALM / "online"
    if readme is None:
        readme = (REALM / "foreign/openrattle/README.md").read_text(encoding="utf8")
    rows = [line for line in readme.splitlines() if line.startswith("| [`")]
    documented = set()
    for row in rows:
        link, packages, _ = row.strip("| ").split(" | ")
        path = link.split("`")[1]
        if link != f"[`{path}`](../../online/{path})":
            raise ValueError(f"broken caller link {link}")
        for package in packages.split(", "):
            entry = (path, package.strip("`"))
            if entry in documented:
                raise ValueError(f"duplicate entry in Open Rattle callers {entry}")
            documented.add(entry)
    actual = set()
    for build in online.rglob("BUILD.bazel"):
        text = build.read_text(encoding="utf8")
        for package in set(re.findall(r"//realm/foreign/openrattle/(\w+)", text)):
            uses = {p.relative_to(online).as_posix() for p in (build.parent / "src").rglob("*.rt")
                    if re.search(rf"\b{package}::", p.read_text(encoding="utf8"))}
            if not uses:
                raise ValueError(f"check callers of {package} in {build}")
            actual.update((path, package) for path in uses)
    if not actual or actual != documented:
        raise ValueError(f"check Open Rattle callers {sorted(actual ^ documented)}")
    return rows


def sources():
    folder = REALM / "foreign/openrattle"
    doc = read(folder / "SOURCES.json")
    own = foreign.OWN
    callers()
    files = {p.relative_to(folder).as_posix() for p in folder.rglob("*") if p.is_file()}
    if files != own.union(doc["files"], doc["ours"]) or not all((folder / f).read_bytes().strip() for f in own):
        raise ValueError("missing notice, licence or unexpected foreign file")
    if doc["license"] != "Apache-2.0" or doc["commit"] != "f9cd6f89d1423695806cc7320c71807d98fb471c":
        raise ValueError("review the changed client")
    return {"commit": doc["commit"], "license": doc["license"], "files": foreign.check(folder),
            "metadata": {name: digest(folder / name) for name in sorted(own)}}


def known_steps(groups, suite, steps):
    """A difference can only be named at a step that was recorded."""
    for item in groups:
        if item["suite"] == suite and item["step"] not in steps:
            raise ValueError(f"unknown step {suite}/{item['step']}")


def catalogue(groups):
    result = {}
    for path in sorted(ARCHIVES.glob("*.json.gz")):
        suite = path.name.removesuffix(".json.gz")
        if suite in {"players", "world", "migrated"}:
            continue
        with gzip.open(path) as f:
            data = json.load(f)
        steps = [s["name"] for s in data["steps"]]
        if not steps or len(set(steps)) != len(steps):
            raise ValueError(f"empty or duplicate steps in {suite}")
        # Like api_replay.mjs, count HTTP requests with a response, including
        # each member of a concurrent batch. Socket events have no method.
        answered = [(req, reply) for step in data["steps"]
                    for req, reply in zip(step["requests"], step["responses"])
                    if req.get("method") and reply is not None]
        # The locked player sees a state refusal before the missing target is checked.
        deferred = sum(1 for req, reply in answered
                       if req["url"].split("?")[0] in ("/api/v1/pvp/scout", "/api/v1/pvp/challenge")
                       and isinstance(error := (reply.get("json") or {}).get("error"), dict)
                       and error.get("code") in ("ENCOUNTER_SITE_LOCKED", "EXPEDITION_LOCKED")
                       and "targetId" not in (req.get("body") or {}))
        result[suite] = {"steps": len(steps), "requests": len(answered), "sha256": digest(path)}
        if deferred:
            result[suite]["deferred"] = deferred
        known_steps(groups, suite, steps)
    cases = {path.stem for path in (REFERENCE / "cases").glob("*.mjs")}
    # SERVER_REFERENCE can name a lab from before the outside services were recorded.
    required = {"outside", "draining", "degraded", "guards", "ranks"}
    required.update(p.stem for p in (ROOT / "online/reference/cases").glob("*.mjs") if p.stem.startswith(SERVICES))
    missing = required - result.keys()
    if missing or cases != result.keys():
        raise ValueError(f"check reference suites {sorted(missing | (cases ^ result.keys()))}")
    if (others := {g["suite"] for g in groups} - result.keys()) and others - later_catalogue(groups).keys():
        raise ValueError("named suite missing from recordings")
    return result


def later_catalogue(groups):
    """What a later version of the original has recorded. Its named differences are rules that are newer still."""
    result = {}
    for path in sorted(LATER.glob("*.json.gz")):
        suite = path.name.removesuffix(".json.gz")
        with gzip.open(path) as stream:
            steps = [s["name"] for s in json.load(stream)["steps"]]
        known_steps(groups, suite, steps)
        result[suite] = {"steps": len(steps), "sha256": digest(path)}
    if (not result or result.keys() != {path.stem for path in LATER.glob("*.mjs")}
            or any(not name.startswith("later-") or not suite["steps"] for name, suite in result.items())):
        raise ValueError("check the recordings of the later version")
    return result


def bot_catalogue():
    """What the native bot must replay, including its exchanges with the native server."""
    bot = ROOT / "online/bot"
    result = {}
    for folder in (bot, bot / "pairs"):
        cases = {path.stem for path in (folder / "cases").glob("*.mjs") if not path.name.startswith("redis-")}
        recordings = folder / "recordings"
        archives = {path.name.removesuffix(".json.gz") for path in recordings.glob("*.json.gz") if not path.name.startswith("redis-")}
        if not cases or cases != archives:
            raise ValueError(f"check bot suites in {folder.name}: {sorted(cases ^ archives)}")
        for name in sorted(cases):
            if name.startswith("pair-") != (folder != bot):
                raise ValueError(f"misplaced bot suite {name}")
            with gzip.open(recordings / (name + ".json.gz")) as stream:
                rows = json.load(stream)
            if not isinstance(rows, list) or not rows:
                raise ValueError(f"empty or invalid bot recording {name}")
            if name == "fatal":
                # run.mjs ends the native case at the permanent refusal. Only the original keeps polling.
                end, = [i for i, row in enumerate(rows) if row["name"] == "refused"]
                rows = rows[:end + 1]
            result[name] = {"calls" if name.startswith("pure-") else "steps": len(rows)}
            if name in bot_replay.PAIRED:
                projected = bot_replay.paired(bot, name)[name]
                changed = {str(i): row["name"] for i, (row, new) in enumerate(zip(rows, projected, strict=True), 1) if row != new}
                if changed != bot_replay.PAIRED[name][0]["steps"]:
                    raise ValueError("wrong paired bot changes")
                result[name]["named"] = len(changed)
    if "pair-trouble" not in result:
        raise ValueError("missing paired ticket recovery suite")
    return result


def ticket_steps():
    """The server's own export command has no HTTP requests, so its recording stands apart from the suites."""
    with gzip.open(ARCHIVES / "tickets.cli.gz") as stream:
        return len(json.load(stream))


def expected():
    groups = read(named.DEFAULT)
    named.names(groups)
    if len({(g["suite"], g["step"]) for g in groups}) != len(groups):
        raise ValueError("duplicate step")
    for item in groups:
        contract, _, words = item["reference"].partition(", ")
        file = REALM / "online" / contract
        if not file.is_file():
            raise ValueError(f"missing contract {contract}")
        if not words or words not in " ".join(file.read_text(encoding="utf8").split()):
            raise ValueError(f"{contract} does not say {words!r}")
    return groups


def statement_counts(text):
    """The table of a trial or a document: for each request its statements, the waits for them, those after the lock, and the rows read."""
    rows = re.findall(r"^\| (.+?) \| (\d+) \| (\d+) \| (\d+) \| (\d+) \|$", text, re.M)
    if len({label for label, *_ in rows}) != len(rows):
        raise ValueError("repeated statement count")
    return {label: list(map(int, values)) for label, *values in rows}


def stated():
    """The counts that the hosting guide builds on."""
    return statement_counts((REALM / "online/trial/STATEMENTS.md").read_text(encoding="utf8"))


def assignment(script, name):
    tree = ast.parse((REALM / "online/trial" / script).read_text(encoding="utf8"))
    value, = [node.value for node in ast.walk(tree) if isinstance(node, ast.Assign)
              and any(isinstance(t, ast.Name) and t.id == name for t in node.targets)]
    return value


# These scripts name their cases in a list.
LISTED = ("check.py", "people.py", "hall.py", "link.py", "shared_world.py", "shared_numbers.py", "shared_costs.py", "raid_sets.py",
          "attributes.py", "companions.py", "repairs.py", "beside.py", "scenes.py", "trips.py", "announced.py", "by_hand.py",
          "dungeon.py", "chests.py")


def trial_cases():
    cases = {file: [test.id for test in assignment(file, "TESTS").elts] for file in LISTED}
    cases["rounds.py"] = [key.value for key in assignment("rounds.py", "TESTS").keys]
    # These trials register cases in several ways, including aliases and closures.
    # Require each result even if the trial stops selecting it by default.
    cases["outside.py"] = ["scheduled"]
    cases["hosted.py"] = ["settings", "outside_settings", "stripe_settings", "unreachable", "log_levels", "origins", "letters", "health", "tls",
                          "memory", "outage", "batches", "prebuilt", "unbuilt", "beside", "lifecycle", "preflight",
                          "notice_backlog", "triage_queue"]
    cases["jobs.py"] = ["retention"]
    cases["payments.py"] = ["guards", "ownership", "recovery", "concurrent", "causes", "transport", "farewell"]
    cases["push.py"] = ["settings", "local", "legacy_tls", "outcomes", "commits", "limits", "bound", "services", "rest",
                        "page_retry", "wins", "pages", "broadcast", "periodic", "disabled", "refresh", "explore"]
    cases["discord_links.py"] = ["links", "code_lifetime", "conflicts", "duels", "final_read", "failures", "ranking",
                                 "catalogue", "ingredients"]
    cases["discord_desk.py"] = ["messages", "adjustments", "race", "tickets", "webhook", "delivery", "notices", "concurrent_receipts",
                                "clocks", "overlapping_scans", "episodes", "scout", "launch", "finish", "appearance", "kill", "wipe"]
    cases["statements.py"] = [label for label, _, _ in ast.literal_eval(assignment("statements.py", "CASES"))]
    if any(not names or len(set(names)) != len(names) for names in cases.values()):
        raise ValueError("missing or repeated trial case")
    return cases


def trials():
    folder = REALM / "online/trial"
    # These scripts have their own modes. Every world case needs fresh rows.
    modes = assignment("world.py", "trials")
    special = {"world": [key.value for key in modes.keys], "battle": ["read", "settle", "routes"],
               "storm": ["./online players=40 seconds=2 seed=51", "./online players=200 seconds=2 seed=202"],
               "measure": ["./online ./load 10 8 read 2 1", "./online ./load 10 8 write 2 1"],
               "settle": [""], "statements": [""], "bootstrap": [""], "gear": [""], "rows": [""],
               "faults": ["check"], "discord_tools": ["./botstandstill"]}
    special["awards_scale"] = ["./online 1000 pages", "./online 5000 pages", "./online 20000 pages",
                               "./online 20000 weekly", "./online 20000 end"]
    special["office"] = ["./online", "./online repairs", "./online winners", "./online integration"]
    scripts = {path.stem for path in folder.glob("*.py")}
    if special.keys() - scripts:
        raise ValueError("missing trial script")
    runs = [f"{name}.py {args}".strip() for name in sorted(scripts) for args in special.get(name, ["./online"])]
    return [*runs, "near.py"]


COMPARE = {"api_replay": ("api", "online/reference/recordings"), "live_replay": ("online/live",),
           "letters": ("online/mail",), "mail_replay": ("mail",), "pvp_replay": ("pvp",),
           "friend_replay": ("friends",)}


# Each line follows the assertions in the named trial. A different command's
# success cannot stand in for a missing cut or a skipped recovery check.
CUTS = ("before", "after", "late")
RECOVERY = {
    "battle.py routes": [f"{cut} COMMIT, one receipt, 250 turns spent, 20 XP granted" for cut in CUTS],
    "entry.py ./online": [
        f"ok registration with connection lost {cut} COMMIT, verification refused={refused}"
        for cut, refused in (("before", False), ("after", False), ("after", True))
    ],
    "world.py lost": [*(f"2500 turns, disconnect {cut} COMMIT, one debit, log and receipt" for cut in CUTS[:2]),
                      "100 turns with a fight, disconnect with each packet, one debit, kill, log and receipt"],
    "settle.py": [f"ok lost COMMIT ({cut}): one settlement, one receipt, one message" for cut in CUTS],
    "mail.py ./online": ["lost COMMIT, recovered receipt, deferred refusal, concurrent resend and replacement"],
    "office.py ./online repairs": [
        "first pair released while last waits, failed pair rolled back, one error, retry behind new character",
        "lost character and final audit COMMIT replies, no double credit or audit",
    ],
}
