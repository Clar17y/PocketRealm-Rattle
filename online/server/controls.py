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
# The PostgreSQL client. A file of ours in it sends several statements together.
CLIENT = "foreign/openrattle/postgres"
# These faults of the account letters need a mail service, so exercise.py tries them, in this order.
LETTERS = ("second_reward", "letter")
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
    "link/wire": {
        "read_natural.shorter": ("_ => None", '_ => Some((0, &b"more than there was"[..]))'),
        "read_text.shorter": ("?), rest)", '?), &b"more than there was"[..])'),
        "read_list.shorter": ("(items), rest)", '(items), &b"more than there was"[..])'),
        "read_map.shorter": ("(members), rest)", '(members), &b"more than there was"[..])'),
        "read_value.shorter": ("(Json::Null, rest)", "(Json::Null, bytes)"),
    },
    "live": {"delay.ping": ("INTERVAL", "TIMEOUT"), "delay.pong": ("TIMEOUT", "INTERVAL"),
             "fits.bounded": ("return false", "return true")},
    "mail/pure": {
        "delay.bounded": ("{ 10 }", "{ 11 }"),
        "delay.last": ("tries == 1", "tries <= 2"),
    },
    "shared/champion/pure": {
        "days_ms.exact": ("86_400_000", "86_400_001"),
        "start.current": ("else { now }", "else { expiry }"),
        "start.retained": ("{ expiry }", "{ now }"),
        "start.choice": ("{ expiry }", "{ expiry.saturating_add(1) }"),
        "fresh.age": ("<= 300", "<= 301"),
        "retry.last": ("tries < 2", "tries <= 2"),
    },
    "push/pure": {
        "expired.only": ("status == 404", "status >= 404"),
        "expired.missing": ("status == 404", "status == 410"),
        "expired.gone": ("status == 410", "status == 404"),
        "fits.room": ("4079", "4080"),
        "fits.accept": ("4079", "4078"),
        "plaintext.final_mark": ("bytes.push(2)", "bytes.push(1)"),
        "record.frame": ("16, 0, 65", "16, 0, 64"),
    },
    "parts/discord/desk": {
        "grant.small": ("5 +", "6 +"),
        "grant.cap": ("500u32", "501u32"),
        "grant.full": ("500u32", "502u32"),
    },
    "parts/discord/member/pure": {
        "expiry.later": ("saturating_add", "saturating_sub"),
        "expiry.code": ("900_000", "900_001"),
        "expiry.challenge": ("120_000", "120_001"),
        "offset.bound": ("min(100)", "min(101)"),
        "offset.exact": ("mul(10)", "mul(9)"),
        "fresh.disabled": (" < seconds", " <= seconds"),
        "fresh.expired": ("min(900)", "min(901)"),
    },
    "parts/awards": {
        "bonus.exact": ("5 +", "6 +"), "bonus.positive": ("5 +", "4 +"),
        "centered.exact": ("size / 2", "size / 3"),
        "centered.bounded": ("total.saturating_sub(size)", "size.saturating_sub(total)"),
    },
    "parts/battle": {"seconds.exact": ("1000", "1001")},
    "parts/entry": {"default_lifetime.access": ("900", "901"), "default_lifetime.rotation": ("2_592_000", "900")},
    "parts/goods": {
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
    # Each new exit of `road` has goals of its own, so the hand proofs of the loop stay as they are.
    "shared/numbers": {
        "bar.most": (" && up <= MOST", ""),
        "whole.inside": (" && lowest <= whole", ""),
        "points.within": ("if down <= level { down } else { level }", "down"),
        "road.ambushes": ("let mut hits", "if turns == 1 { return (Vec::new(), next(seed)); }\n    let mut hits"),
        "road.order": ("let mut hits", "if turns == 1 { return (vec![2], next(seed)); }\n    let mut hits"),
        "road.word": ("let mut hits", "if turns == 0 { return (Vec::new(), bar); }\n    let mut hits"),
        "unit_cost.exact": ("else { base }", "else { base * event }"),
        "gather.unit": ("unit_cost(base, event)", "unit_cost(30, event)"),
        "gather.spent": ("as u64 * unit as u64", "as u64 * base as u64"),
        "swing.up": (".round()", ".ceil()"),
        "swing.down": (" - one / two)", ")"),
        "swing.most": ("(up.min(k), ", "(up, "),
    },
    "shared/pools": {"projected.exact": ("{ stored }", "{ 0 }"), "projected.bounded": ("{ cap }", "{ stored }"),
                     "regained.bounded": ("(gain), cap)", "(gain), gain)")},
    "shared/sets": {"part.exact": ("/ 100)", "/ 101)"),
                    "part.bound": (".min(whole as u64)", ".min(4_294_967_295)")},
    "shared/stats": {"fp.exact": ("cast(n)", "cast(0u32)"),
                     "again.exact": ("(false, seed)", "(false, word)"),
                     "glancing.exact": ("max(1)", "max(2)"),
                     "glancing.least": ("part.max(1)", "part")},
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


def local_root(folder, source):
    if source.startswith("//"):
        return (ROOT / source[2:].replace(":", "/")).relative_to(folder).as_posix()
    return source


def packages():
    for rule in sorted(ONLINE.rglob("BUILD.bazel"), key=Path.as_posix):
        body = rule.read_text(encoding="utf8")
        # The build copies these files from other packages. There is nothing here to change.
        made = re.findall(r'"([^"]+)"', " ".join(re.findall(r"\bgenrule\([^)]*?\bouts = \[([^\]]*)\]", body)))
        targets = {}
        for kind, name, options in re.findall(r'rattle_(library|binary)\(\s*name\s*=\s*"(\w+)"([^)]*)', body):
            root = re.search(r'\broot\s*=\s*"([^"]+)"', options)
            source = local_root(rule.parent, root[1]) if root else ("src/lib.rt" if kind == "library" else "src/main.rt")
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
    pending = {(crate, key): pair for crate, cases in EDITS.items() for key, pair in cases.items()}
    # The bot trials already exercise all clauses of the bot and its shared HTTPS client.
    for case in json.loads((ONLINE / "bot/trial/faults.json").read_text(encoding="utf8")):
        if case.get("proof"):
            crate = case["file"].split("/src/")[0]
            key = case["name"]
            if (crate, key) in pending:
                raise ValueError(f"duplicate control for {crate}/{key}")
            pending[crate, key] = case["old"], case["new"]
    for crate, _ in packages():
        for path in sorted((ONLINE / crate / "src").rglob("*.rt"), key=Path.as_posix):
            text = path.read_text(encoding="utf8")
            for match in re.finditer(r"(?m)^\s*(ensures|requires)\s+(\w+)\s*\{", text):
                function = re.findall(r"\bfn (\w+)[(<]", text[:match.start()])[-1]
                key = function + "." + match[2]
                if match[1] != "ensures" or (crate, key) not in pending:
                    raise ValueError(f"need a new control for {crate}/{key}")
                old, new = pending.pop((crate, key))
                start = text.index("\n{\n", match.end())
                end = text.index("\n}", start) + 1
                body = text[start:end]
                if body.count(old) != 1 or old == new:
                    raise ValueError(f"stale mutation {crate}/{key}")
                yield crate, key, path, text[:start] + body.replace(old, new) + text[end:]
    if pending:
        raise ValueError(f"stale controls {sorted(pending)}")


def outside_edits(helper):
    """Only the disposable runtime copy gets these switches. Each SQL variant stays a fixed statement."""
    switch = helper.switch
    scout = "onlinenews::notify_player(tx, target, onlinenews::Notice::Scout(name))?;"
    later = "let _ = tx.after_commit(move || { service.queue.put(job); });"
    guard = "provided.is_empty() || !crypto::ct::eq(expected, &crypto::sha2::sha256(provided.as_bytes()))"
    return {
        "shared/champion/src/lib.rt": [
            ("let accounts = tx.ask(", f'let accounts = tx.ask(if {switch("siblings")} {{ '
             '"SELECT (extract(epoch FROM premium_expires_at)*1000)::bigint FROM accounts WHERE id = $1::text" } else { '),
            ('FROM accounts WHERE id = $1::text FOR UPDATE",', 'FROM accounts WHERE id = $1::text FOR UPDATE" },'),
            ("if let Some(saved) = previous(tx, input)? { return", "if let Some(saved) = previous(tx, input)? { "
             f'if {switch("double_grant")} {{ tx.ask("UPDATE accounts SET premium_expires_at=premium_expires_at'
             " + interval '30 days' WHERE id=$1\", &[&account_id])?; } return"),
            ("if saved.player_id == input.player_id", f'if {switch("wrong_owner")} || saved.player_id == input.player_id'),
            ("let tag = pure::signature(secret, raw,", f'let mut bytes = raw.to_vec(); if {switch("changed_bytes")} {{ bytes.push(32); }} '
             "let raw = bytes.as_slice(); let tag = pure::signature(secret, raw,"),
        ],
        "app/src/entry.rt": [(guard, f'!({switch("bot_key")}) && ({guard})')],
        "works/src/act.rt": [
            ("if next == Next::Ask { next = ", "if next == Next::Ask { "
             f'if {switch("lost_notice")} {{ ends.delivery.clear(); }} next = '),
        ],
        "parts/people/src/duel.rt": [(scout, f'{scout} if {switch("twice_scout")} {{ {scout} }}')],
        "triage/src/lib.rt": [
            ("if !queue.as_ref()", f'if {switch("twice_ticket")} {{ if let Some(q) = queue {{ q.put(body.clone()); }} }} if !queue.as_ref()'),
        ],
        "parts/discord/src/notes.rt": [("if links.is_empty()", f'if !({switch("unlinked")}) && links.is_empty()')],
        "parts/discord/src/sweep.rt": [
            ("WHERE delivered_at<TIMESTAMP", "WHERE COALESCE(delivered_at,CASE WHEN $2::boolean THEN created_at END)<TIMESTAMP"),
            ("&[&cutoff])?;", f'&[&cutoff, &({switch("pending")})])?;'),
        ],
        "parts/discord/member/src/reads.rt": [
            ("p.season.is_none() || p.active", f'p.season.is_none() || (p.active && !({switch("season_rank")}))'),
        ],
        "parts/discord/src/xp.rt": [("grant(old.daily.max(0) as u32,", f'grant(if {switch("over_cap")} {{ 0 }} else {{ old.daily.max(0) as u32 }},')],
        "parts/discord/member/src/links.rt": [
            ("AND used_at IS NULL AND expires_at>", "AND (used_at IS NULL OR $3::boolean) AND ($4::boolean OR expires_at>"),
            ("'1 ms'\n        RETURNING discord_guild_id,discord_user_id", "'1 ms')\n        RETURNING discord_guild_id,discord_user_id"),
            ("&digest(secret, code), &now]", f'&digest(secret, code), &now, &({switch("reuse_code")}), &({switch("late_code")})]'),
        ],
        "parts/discord/member/src/duels.rt": [
            ("AND status='pending' AND target_discord_user_id", "AND (status='pending' OR $4::boolean) AND target_discord_user_id"),
            ('target_player_id", &[&id, &user, &now]', 'target_player_id", &[&id, &user, &now, &(' + switch("repeat_duel") + ')]'),
        ],
        "push/src/lib.rt": [
            ("player: &device.player", f'player: if {switch("push_player")} {{ &device.id }} else {{ &device.player }}'),
            ("wire::PER_SERVICE,", f'if {switch("push_service")} {{ wire::THREADS }} else {{ wire::PER_SERVICE }},'),
            ("if timeouts().resting", f'if !({switch("push_rest")}) && timeouts().resting'),
            ("DESC LIMIT 10", "DESC LIMIT (CASE WHEN $4::boolean THEN 11 ELSE 10 END)"),
            ("&kind.preference(), &true]", f'&kind.preference(), &true, &({switch("push_limit")})]'),
            ("&note.kind.preference(), &false]", f'&note.kind.preference(), &false, &({switch("push_limit")})]'),
            ("Ok(devices) => {", f'Ok(devices) => {{ if {switch("empty_page")} && devices.is_empty() {{ return Some(()); }}'),
            ("let bots = tx.aside(|tx| {", f'if {switch("bot_device")} {{ '
             'tx.ask(DEVICES, &[&players, &kind.preference(), &true, &false])?; } let bots = tx.aside(|tx| {'),
            ("Err(_) => self.report(note.kind, 0),", f'Err(_) => {{ if {switch("push_page")} {{ return None; }} '
             'self.report(note.kind, 0); }'),
            (later, f'if {switch("push_early")} {{ service.queue.put(job); }} else {{ {later} }}'),
            ("if expired(status)", f'if expired(status) && !(status == 410 && {switch("gone_push")})'),
        ],
        "app/src/settings.rt": [("if comparison { onlinehttps::Reach::Any", f'if comparison || {switch("private_push")} {{ onlinehttps::Reach::Any')],
    }


def trial_edits():
    helper = trial_faults()
    outside = outside_edits(helper)
    paths = (f"../{CLIENT}/src/batch.rs", "base/src/line.rt", "base/src/lib.rt",
             "works/src/act.rt", "works/src/board.rt", "app/src/entry.rt", "app/src/lib.rt",
             "parts/entry/src/starter.rt", "parts/office/src/wheel.rt", "parts/rounds/src/raid_stats.rt", "limits/waits/src/lib.rt",
             "parts/rounds/src/boss_resolve.rt", "parts/battle/src/lib.rt", "parts/battle/src/sites.rt",
             "link/src/link.rt", "link/src/listen.rt", "shared/numbers/src/table.rt", "shared/numbers/src/gear.rt",
             "shared/fighters/src/lib.rt", "shared/fighters/src/hunt.rt", "shared/fighters/src/template.rt", "shared/bag/src/lib.rt",
             "shared/gear/src/lib.rt", "shared/growth/src/lib.rt", "shared/progress/src/lib.rt", "app/src/check.rt",
             "parts/goods/src/inventory.rt", "parts/battle/src/clear.rt", "parts/battle/src/load.rt", "parts/battle/src/templates.rt",
             "parts/battle/src/session.rt", "parts/battle/src/dungeon/ranking.rt", "parts/people/src/friends.rt",
             "parts/world/src/travel.rt", "parts/world/src/cache.rt", "parts/rounds/src/shop.rt", "parts/rounds/src/admin.rt",
             "parts/rounds/src/layout.rt", "parts/rounds/src/raid_party.rt",
             "parts/rounds/src/solo.rt", "parts/world/src/scenes.rt", "shared/events/src/personal.rt",
             *helper.REPAIRS, *helper.RULES, *outside)
    for name in dict.fromkeys(paths):
        text = (ONLINE / name).read_text(encoding="utf8")
        changed = helper.change(name, text)
        if name == "works/src/act.rt":
            # Enqueue the letter before knowing whether the write commits.
            keep = "self.ends.delivery.push(Box::new(enqueue));"
            changed = helper.replace(changed, keep, "if " + helper.switch("letter") + " { enqueue(); } else { " + keep + " }")
        for old, new in outside.get(name, ()):
            changed = helper.replace(changed, old, new)
        yield name, changed
    # The same contract both earns a payment and causes a level change. Exercise the
    # two independent observations in settle.rise before the real statements run.
    name = "shared/settle/src/lib.rt"
    write = "write(tx, book, members, &before)?;"
    changes = ('if ' + helper.switch("twice") + ' { book.sums.treasury = book.sums.treasury.saturating_mul(2); }\n'
               '        if ' + helper.switch("reverse") + ' { book.log.reverse(); }\n        ')
    yield name, helper.replace(helper.change(name, (ONLINE / name).read_text(encoding="utf8")), write, changes + write)


def harmless(targets):
    return sorted(f"{crate}/{root}" for crate, roots in targets.items() for root in roots.values())


def plan():
    proofs = [f"{crate}/{key}" for crate, key, _, _ in mutations()]
    cases = {script: {fault: case for fault, (case, _) in faults.items()} for script, faults in trial_faults().CASES.items()}
    switches = re.findall(r'== Some\("(\w+)"\)', "\n".join(text for _, text in trial_edits()))
    settlement = ["twice", "reverse", "other_guild"]
    if not {*LETTERS}.union(settlement, *cases.values()).issubset(switches):
        raise ValueError("missing runtime fault switch")
    cases["check.py"]["stale"] = "order"
    return {"proof": proofs, "harmless": harmless(dict(packages())), **cases, "mail.py": [*LETTERS], "settle.py": settlement,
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
    # botstandstill has its root in the gate subpackage. Point both srcs and root
    # at the disposable file so Bazel actually builds the harmless edit.
    rule = (src / "BUILD.bazel").read_text(encoding="utf8")
    for source in re.findall(r'\broot\s*=\s*"(//[^"]+)"', rule):
        local = local_root(src, source)
        (dest / local).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src / local, dest / local)
        rule = rule.replace(f'"{source}"', f'"{local}"')
    (dest / "BUILD.bazel").write_text(rule, encoding="utf8", newline="\n")


def prove(parent):
    targets = dict(packages())
    good = []
    for crate, roots in targets.items():
        dest = parent / "good" / crate / "copy"
        copy_crate(crate, dest)
        for name, source in roots.items():
            with (dest / source).open("a", encoding="utf8") as file:
                file.write("\npub fn unchanged(value: bool) -> bool { if value { true } else { false } }\n")
            good.append(label(dest, name))
    # Keep each control visible in bounded logs even for crates with many dependencies.
    subprocess.run([*BAZEL, "--show_result=0", *good], cwd=ROOT, check=True)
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
    client = tree.parent / CLIENT
    shutil.copytree(ONLINE.parent / CLIENT, client)
    for rule in tree.rglob("BUILD.bazel"):
        text = rule.read_text()
        for old, new in (("online/", f"{tree.relative_to(ROOT).as_posix()}/"), (CLIENT, client.relative_to(ROOT).as_posix())):
            text = text.replace(f"//realm/{old}", f"//{new}")
        rule.write_text(text)
    for name, changed in trial_edits():
        (tree / name).write_text(changed, encoding="utf8")
    settle = "shared/settle/trials"
    parts = {"link/trials/link_trial": "link", "works/trials/exercise": "exercise", "base/trials/packets": "packets"}
    subprocess.run([*BAZEL, label(tree / "app", "online"), label(tree / "app", "standstill"), label(tree / settle, "settle_trial"),
                    *(label(tree / name.rpartition("/")[0], name.rpartition("/")[2]) for name in parts)], cwd=ROOT, check=True)
    built = ROOT / "bazel-bin" / tree.relative_to(ROOT)
    shutil.copy2(built / "app/online", output / "bin/faulty")
    shutil.copy2(built / "app/standstill", output / "bin/standstill")
    # The healthy ones stay, because their ordinary trials run after this build.
    # Bazel's files are read-only, so nobody can write over the one of an earlier run.
    for program, name in parts.items():
        (output / f"bin/faulty_{name}").unlink(missing_ok=True)
        shutil.copy2(built / program, output / f"bin/faulty_{name}")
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
