"""Mutation checks in disposable Bazel packages. The original files are never edited."""
import ast
import importlib.util
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[2]
ONLINE = ROOT / "realm/online"
TRIAL = ONLINE / "trial"
BAZEL = ["bazel", "--batch", "--ignore_all_rc_files", "build"]
# Each pair is confined to the named function body. Keep the specification intact.
EDITS = {
    "app": {
        "cooldown.global": ("2000", "2001"),
        "cooldown.other": ("1000", "999"),
    },
    "desk": {
        "again.ends": ("tries < MOST", "tries <= MOST"),
        "again.only": ("Next::Busy", "Next::Broken"),
        "after.onward": ("    Reply::Lost => Next::Ask", "    Reply::Lost => Next::Commit"),
        "after.saved": ("Reply::Done => Next::Commit", "Reply::Done => Next::Saved"),
        "after.undone": ("    Reply::Lost => Next::Ask", "    Reply::Lost => Next::Busy"),
        "after.unknown": ("Reply::Done => Next::Commit", "Reply::Done => Next::Ask"),
        "after.ends": ("Reply::Missing => again(tries)", "Reply::Missing => Next::Again"),
        "has.exact": ("[] => false", "[] => true"),
        "free.exact": ("[] => true", "[] => false"),
        "join.exact": ("\n    taken\n", "\n    Vec::new()\n"),
        # Give the new exit its own proof obligations, leaving the loop and its lemmas alone.
        "pick.exact": ("let mut taken", "if waiting.len() == 1 { return 0; }\n    let mut taken"),
        "pick.bound": ("let mut taken", "if waiting.is_empty() { return 1; }\n    let mut taken"),
        "pick.chosen": ("let mut taken", "if waiting.len() == 2 { return 0; }\n    let mut taken"),
        "pick.first": ("let mut taken", "if waiting.len() == 1 { return 1; }\n    let mut taken"),
        "pick.idle": ("let mut taken", "if !busy.is_empty() { return 0; }\n    let mut taken"),
        "pick.order": ("let mut taken", "if waiting.len() == 2 { return 1; }\n    let mut taken"),
    },
    "limits": {"remaining.exact": ("most.saturating_sub(count)", "count.saturating_sub(most)"),
               "seconds.exact": ("999", "998")},
    "live": {"delay.ping": ("INTERVAL", "TIMEOUT"), "delay.pong": ("TIMEOUT", "INTERVAL"),
             "fits.bounded": ("return false", "return true")},
    "mail/pure": {
        "space.limit": ("< 256", "<= 256"),
        "remaining.limit": ("65536", "65537"),
        "remaining.room": ("65536", "65535"),
        "visible.single": (">= 33", ">= 10"),
        "delay.bounded": ("{ 10 }", "{ 11 }"),
        "delay.last": ("tries == 1", "tries <= 2"),
    },
    "parts/awards": {
        "bonus.exact": ("5 +", "6 +"), "bonus.positive": ("5 +", "4 +"),
        "centered.exact": ("size / 2", "size / 3"),
        "centered.bounded": ("total.saturating_sub(size)", "size.saturating_sub(total)"),
    },
    "parts/battle": {"seconds.exact": ("1000", "1001")},
    "parts/entry": {"default_lifetime.access": ("900", "901"), "default_lifetime.rotation": ("2_592_000", "900")},
    "parts/goods": {
        "bounded.offense": ("b.0.min(1_000_000)", "b.0"),
        "bounded.defense": ("b.3.min(1_000_000)", "b.3"),
        "bounded.utility": ("b.9.min(1_000_000)", "b.9"),
        "repair_price.exact": ("75", "76"), "repair_price.bounds": ("50u32", "49u32"),
        "decay.bounds": ("kit::decay(limit, word)", "0"),
        "decay.legendary": ("kit::decay(limit, word)", "2"),
    },
    "parts/office": {
        "parse_roulette_bet.tags": ("kind: 0, shape: 1, a: 37", "kind: 10, shape: 1, a: 37"),
        "parse_roulette_bet.numbers": ("kind: 0, shape: 1, a: 37", "kind: 0, shape: 1, a: 38"),
        "wheel_phase.exact": ("50_000", "50_001"),
    },
    "parts/people": {"all_notices.exact": ("scouts && empty", "scouts || empty")},
    "parts/rounds": {"level.bounded": ("{ 100 }", "{ 101 }"),
                     "vacancies.exact": ("capacity.saturating_sub(count)", "count.saturating_sub(capacity)")},
    "parts/world": {"unused.exact": ("budget.saturating_sub(stop)", "budget"),
                    "unused.bound": ("budget.saturating_sub(stop)", "stop")},
    "rows/common": {"in_range.exact": ("<=", "<")},
    "shared/bag": {"available.exact": ("capacity.saturating_sub(used)", "0"),
                   "available.bounded": ("capacity.saturating_sub(used)", "used"),
                   "available.full": ("capacity.saturating_sub(used)", "capacity")},
    "shared/fighters": {"several.exact": ("ranged || magic", "ranged && magic")},
    "shared/gear": {"warning.exact": ("above && low", "above || low"), "warning.exclusive": ("!broken", "broken")},
    "shared/ground": {"target.exact": ("14_400_000", "14_400_001")},
    "shared/growth": {"elapsed.exact": ("{ age }", "{ 0 }"), "elapsed.bounded": ("{ 31_536_000_999 }", "{ 31_536_001_000 }")},
    "shared/hand": {"packed.marked": ("MARK + ", ""),
                    "halves.whole": ("% 4_294_967_296", "% 4_294_967_295"),
                    "joined.whole": ("* 4_294_967_296", "* 4_294_967_295"),
                    "bounded.bound": ("1_000_000", "1_000_001")},
    "shared/news/pure": {"chat_rate_limit_ms.positive": ("ZONE_RATE_LIMIT_MS", "999"),
                         "chat_rate_limit_ms.bounded": ("WORLD_RATE_LIMIT_MS", "2001"),
                         "rate_limit_cutoff.monotone": ("now_ms.saturating_sub(window_ms)", "window_ms")},
    "shared/pools": {"projected.exact": ("{ stored }", "{ 0 }"), "projected.bounded": ("{ cap }", "{ stored }")},
    "turns": {"known.bound": ("31_535_990_000", "31_536_000_000"),
              "known.same": ("{ elapsed }", "{ 0 }"),
              "known.full": ("31_535_990_000", "31_535_980_000"),
              "known.part": ("% 10_000", "% 1000")},
    "words": {"fits.exact": ("< more", "<= more")},
}


def trial_faults():
    spec = importlib.util.spec_from_file_location("trial_faults", TRIAL / "faults.py")
    helper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helper)
    return helper


def dictionary(file, name):
    tree = ast.parse((TRIAL / file).read_text(encoding="utf8"))
    values = [node.value for node in ast.walk(tree) if isinstance(node, ast.Assign)
              and any(isinstance(t, ast.Name) and t.id == name for t in node.targets) and isinstance(node.value, ast.Dict)]
    value, = values
    return ast.literal_eval(value)


def packages():
    for rule in sorted(ONLINE.rglob("BUILD.bazel"), key=Path.as_posix):
        body = rule.read_text(encoding="utf8")
        # The build copies these files from other packages. There is nothing here to change.
        made = re.findall(r'"([^"]+)"', " ".join(re.findall(r"\bgenrule\([^)]*?\bouts = \[([^\]]*)\]", body)))
        targets = {}
        for kind, name, options in re.findall(r'rattle_(library|binary)\(\s*name\s*=\s*"(\w+)"([^)]*)', body):
            root = re.search(r'\broot\s*=\s*"([^"]+)"', options)
            source = root[1] if root else ("src/lib.rt" if kind == "library" else "src/main.rt")
            if source in made:
                continue
            if not (rule.parent / source).is_file() or source in targets.values():
                raise ValueError(f"missing or ambiguous crate root in {rule}")
            targets[name] = source
        if targets:
            yield rule.parent.relative_to(ONLINE).as_posix(), targets
        elif not made:
            raise ValueError(f"no target in {rule}")


def mutations():
    pending = {(crate, key) for crate, cases in EDITS.items() for key in cases}
    for crate, _ in packages():
        for path in sorted((ONLINE / crate / "src").rglob("*.rt"), key=Path.as_posix):
            text = path.read_text(encoding="utf8")
            for match in re.finditer(r"(?m)^\s*(ensures|requires)\s+(\w+)\s*\{", text):
                function = re.findall(r"\bfn (\w+)\(", text[:match.start()])[-1]
                key = function + "." + match[2]
                if match[1] != "ensures" or (crate, key) not in pending:
                    raise ValueError(f"need a new control for {crate}/{key}")
                pending.remove((crate, key))
                start = text.index("\n{\n", match.end())
                end = text.index("\n}", start) + 1
                old, new = EDITS[crate][key]
                body = text[start:end]
                if body.count(old) != 1 or old == new:
                    raise ValueError(f"stale mutation {crate}/{key}")
                yield crate, key, path, text[:start] + body.replace(old, new) + text[end:]
    if pending:
        raise ValueError(f"stale controls {sorted(pending)}")


def trial_edits():
    helper = trial_faults()
    for name in ("works/src/act.rt", "works/src/board.rt", "app/src/entry.rt", "app/src/lib.rt",
                 "parts/entry/src/starter.rt", *helper.REPAIRS):
        text = (ONLINE / name).read_text(encoding="utf8")
        changed = helper.change(name, text)
        if name == "works/src/act.rt":
            # Enqueue the letter before knowing whether the write commits.
            keep = "self.ends.delivery = Some(Box::new(enqueue));"
            changed = helper.replace(changed, keep, "if " + helper.switch("letter") + " { enqueue(); } else { " + keep + " }")
        yield name, changed
    # The same contract both earns a payment and causes a level change. Exercise the
    # two independent observations in settle.rise before the real statements run.
    name = "shared/settle/src/lib.rt"
    write = "write(tx, book, members, &before)?;"
    changes = ('if ' + helper.switch("twice") + ' { book.sums.treasury = book.sums.treasury.saturating_mul(2); }\n'
               '        if ' + helper.switch("reverse") + ' { book.log.reverse(); }\n        ')
    yield name, helper.replace((ONLINE / name).read_text(encoding="utf8"), write, changes + write)


def harmless(targets):
    return sorted(f"{crate}/{root}" for crate, roots in targets.items() for root in roots.values())


def plan():
    proofs = [f"{crate}/{key}" for crate, key, _, _ in mutations()]
    cases = {script: {fault: case for fault, (case, _) in faults.items()} for script, faults in trial_faults().CASES.items()}
    switches = re.findall(r'== Some\("(\w+)"\)', "\n".join(text for _, text in trial_edits()))
    settlement = ["twice", "reverse"]
    if not {"letter"}.union(settlement, *cases.values()).issubset(switches):
        raise ValueError("missing runtime fault switch")
    cases["check.py"]["stale"] = "order"
    return {"proof": proofs, "harmless": harmless(dict(packages())), **cases, "mail.py": ["letter"], "settle.py": settlement,
            "storm.py": sorted(dictionary("storm.py", "faults"))}


def rejected(log, key):
    function, clause = key.split(".")
    errors = re.findall(r"^error: (.+)$", log, re.M)
    goals = re.findall(r"^    goal ([^,\n]+),", log, re.M)
    return bool("error executing RattleTheorem" in log and len(errors) == 1
                and re.match(r"^`(?:[\w-]+-)?" + function + r"` has goals", errors[0])
                and any(goal.startswith("returns") and goal.endswith("-clause-" + clause) for goal in goals))


def label(path, target):
    return f"//{path.relative_to(ROOT).as_posix()}:{target}"


def copy_crate(crate, dest):
    src = ONLINE / crate
    dest.mkdir(parents=True)
    for folder in ("src", "proofs", "specs"):
        if (src / folder).exists():
            shutil.copytree(src / folder, dest / folder)
    shutil.copyfile(src / "BUILD.bazel", dest / "BUILD.bazel")


def prove(parent):
    targets = dict(packages())
    good = []
    for crate, roots in targets.items():
        dest = parent / "good" / crate
        copy_crate(crate, dest)
        for name, source in roots.items():
            with (dest / source).open("a", encoding="utf8") as file:
                file.write("\npub fn unchanged(value: bool) -> bool { if value { true } else { false } }\n")
            good.append(label(dest, name))
    subprocess.run([*BAZEL, *good], cwd=ROOT, check=True)
    for source in harmless(targets):
        print("harmless", source, flush=True)
    for crate, key, path, text in mutations():
        dest = parent / "bad" / crate / key.replace(".", "_")
        copy_crate(crate, dest)
        source = path.relative_to(ONLINE / crate)
        (dest / source).write_text(text, encoding="utf8")
        names = {root: name for name, root in targets[crate].items()}
        target = label(dest, names[source.as_posix()] if source.as_posix() in names else names["src/lib.rt"])
        result = subprocess.run([*BAZEL, target], cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        if result.returncode != 1 or not rejected(result.stdout, key):
            print(result.stdout[-4000:], file=sys.stderr)
            raise ValueError(f"{crate}/{key} survived or failed for the wrong reason")
        print("refused", crate, key, flush=True)


def faulty(parent, output):
    # All callers must link the same changed works crate, including indirect dependencies.
    tree = parent / "runtime"
    shutil.copytree(ONLINE, tree)
    for rule in tree.rglob("BUILD.bazel"):
        rule.write_text(rule.read_text().replace("//realm/online/", f"//{tree.relative_to(ROOT).as_posix()}/"))
    for name, changed in trial_edits():
        (tree / name).write_text(changed, encoding="utf8")
    settle = "shared/settle/trials"
    subprocess.run([*BAZEL, label(tree / "app", "online"), label(tree / "app", "standstill"),
                    label(tree / settle, "settle_trial")], cwd=ROOT, check=True)
    built = ROOT / "bazel-bin" / tree.relative_to(ROOT)
    shutil.copy2(built / "app/online", output / "bin/faulty")
    shutil.copy2(built / "app/standstill", output / "bin/standstill")
    dest = output / "settlement/bin"
    dest.mkdir(parents=True)
    shutil.copy2(built / settle / "settle_trial", dest)


if __name__ == "__main__":
    inventory = plan()
    if sys.argv[1:] == ["list"]:
        print(json.dumps(inventory, indent=2))
    else:
        with TemporaryDirectory(prefix="proof_controls_", dir=ROOT) as folder:
            if sys.argv[1:] == ["proof"]:
                prove(Path(folder))
            elif len(sys.argv) == 3 and sys.argv[1] == "runtime":
                faulty(Path(folder), Path(sys.argv[2]))
            else:
                raise SystemExit("controls.py list | proof | runtime RUN_DIRECTORY")
