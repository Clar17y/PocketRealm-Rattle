"""Check deliberate faults in the disposable binary.

Use scripts/verify-server.sh faults on Linux. Its controls.py runtime RUN_DIRECTORY
builds the copy with every caller linked to the same modified worker.
Run python3 -B faults.py check in the trial database with the two copies in bin/faulty and bin/standstill.
"""
import os
import re
import subprocess
import sys

# By script the trial that sees each fault, and the words of its failure. Any other failure shows nothing about the fault.
# The trials of rounds.py come last, because they load another starting state.
CASES = {
    "check.py": {
        "release": ("release", r"AssertionError\('wrong release'\)"),
        "disband": ("disband_log", r"AssertionError\(\('disband count', .*\)\)"),
        "unlocked": ("alone", r"AssertionError\(\[200, 200\]\)"),
        "bank": ("mixed", r"AssertionError\(\{'previousTurns': 1000, .*\}\)"),
        "repeat": ("lost", r"AssertionError\(\('after', 99\d, 2\)\)"),
        "assume": ("lost", r"AssertionError\(\('before', 1000, 0\)\)"),
        "early": ("lost", r"AssertionError\(\('late', 99\d, 2\)\)"),
        "busy": ("strangers", r"AssertionError\([1-9]\d*\.\d+\)"),
        "deadlock": ("circle", r"AssertionError\(\(500, \{.*'INTERNAL_ERROR'.*\}, \d+\.\d+\)\)"),
        # If the last worker is late, it still calls one other. The first server ends then, the second has more sleepers.
        "wake": ("farewell", r"TimeoutExpired\(\['\./bin/faulty'\], (10|5)\)"),
        "stop": ("farewell", r"(RemoteDisconnected|ConnectionResetError)\(.*\)"),
        "visit": ("traces", r"AssertionError\(\[\['f'\]\]\)"),
    },
    "faults.py": {
        "unarmed": ("unarmed", r"AssertionError\(\('ranged', 'damageByScalingStat', .*\)\)"),
        "tick": ("tick_sources", r"AssertionError\(\('first tick skill', .*\)\)"),
        "reward": ("negative_xp", r"AssertionError\('ambush XP'\)"),
        "balance": ("saved_balance", r"AssertionError\(\('INSUFFICIENT_POINTS', 200, .*'availablePoints': -4, .*\)\)"),
        "expired": ("fallback", r"AssertionError\(\('character_level', 500, .*'INTERNAL_ERROR'.*\)\)"),
        "link": ("registration", r"AssertionError\(500\)"),
    },
    "payments.py": {
        "lost_grant": ("farewell", r"AssertionError\('lost grant during shutdown'\)"),
        "siblings": ("concurrent", r"AssertionError\('overlapping grants'\)"),
        "double_grant": ("ownership", r"AssertionError\('second grant'\)"),
        "wrong_owner": ("ownership", r"AssertionError\('wrong owner'\)"),
        "changed_bytes": ("ownership", r"AssertionError\('valid signature rejected'\)"),
        "bot_key": ("guards", r"AssertionError\('bot key ignored'\)"),
    },
    "discord_links.py": {
        "season_rank": ("ranking", r"AssertionError\('missing season rank'\)"),
        "reuse_code": ("code_lifetime", r"AssertionError\('used code accepted'\)"),
        "late_code": ("code_lifetime", r"AssertionError\('expired code accepted'\)"),
        "repeat_duel": ("duels", r"AssertionError\('duel resolved twice'\)"),
    },
    "push.py": {
        "push_player": ("bound", r"AssertionError\('parallel sends for one player'\)"),
        "push_service": ("services", r"AssertionError\('sixth send started'\)"),
        "push_rest": ("rest", r"AssertionError\('device did not rest'\)"),
        "push_limit": ("limits", r"AssertionError\('wrong devices'\)"),
        "push_page": ("pages", r"AssertionError\('lost later page'\)"),
        "empty_page": ("pages", r"AssertionError\('lost guild continuation'\)"),
        "bot_device": ("pages", r"AssertionError\('bot lookup undid wipe'\)"),
        "push_early": ("commits", r"AssertionError\('uncommitted push'\)"),
        "private_push": ("local", r"AssertionError\('private address reached'\)"),
        "gone_push": ("outcomes", r"AssertionError\('subscription kept after 410'\)"),
    },
    "discord_desk.py": {
        "pending": ("clocks", r"AssertionError\('pending notice deleted'\)"),
        "twice_scout": ("scout", r"AssertionError\('scout notice count'\)"),
        "lost_notice": ("delivery", r"AssertionError\('lost notice after commit'\)"),
        "twice_ticket": ("delivery", r"AssertionError\('ticket posted twice'\)"),
        "over_cap": ("messages", r"AssertionError\('daily limit'\)"),
        "unlinked": ("notices", r"AssertionError\('unlinked preferences'\)"),
    },
    "rounds.py": {
        "warning": ("boss_columns", r"AssertionError\('boss warning at error'\)"),
        "optional": ("refused_event", r"AssertionError\('silent'\)"),
        "deadline": ("broken_run", r"AssertionError\(\('broken run', 200, .*'status': 'in_progress'.*\)\)"),
        "status": ("expedition_status", r"AssertionError\(\('saved status', 200, .*'status': ''.*\)\)"),
        "signup": ("refused_renewal", r"AssertionError\(\(500, .*'INTERNAL_ERROR'.*\)\)"),
        "undone": ("undone_auto", r"AssertionError\(\(409, \{.*'CONCURRENT_MODIFICATION'.*\}\)\)"),
    },
    "shared_world.py": {
        "second_round": ("openers", r"AssertionError\('more than one round'\)"),
        "any_draw": ("stuck", r"AssertionError\('drawn without the lock'\)"),
        "second_crowns": ("crowns", r"AssertionError\(\[\['character_level', '1', .*\], \['character_level', .*\]\)"),
        "own_count": ("signing", r"AssertionError\(0\)"),
    },
    "beside.py": {
        "any_round": ("boss", r"AssertionError\(\(200, \{.*'roundNumber': 1,.*\}\)\)"),
        "two_fights": ("rooms", r"AssertionError\(\(200, \{.*\}\)\)"),
        "old_values": ("caches", r"AssertionError\('old values stayed'\)"),
        "old_bonus": ("level", r"AssertionError\(\(\[2, 0.*\], \{.*'guild:modifiers:.*\}\)\)"),
        "early_room": ("next_room", r"AssertionError\(\('auto-resolve', 200, \{.*\}, \[\['1'\]\]\)\)"),
    },
}


def switch(name):
    return f'std::env::var("TRIAL_FAULT").ok().as_deref() == Some("{name}")'


def replace(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f"fault site changed: {old}")
    return text.replace(old, new)


# Each switch changes just one expression in the disposable copy.
REPAIRS = {
    "app/src/settings.rt": ("release", "VERSION.to_string()", '"old".to_string()'),
    "parts/hall/src/core.rt": ("disband", "onlineworks::log::enabled(onlineworks::log::INFO)", "false"),
    "parts/people/src/duel.rt": ("unarmed", "styles::scaling(3, left.melee, left.form.ranged, left.form.magic, false)", "0"),
    "parts/battle/src/rounds.rt": ("tick", "source(t.skill)", "None"),
    "shared/foes/src/lib.rt": ("reward", "row.xp_reward.max(0)", "row.xp_reward.max(10)"),
    "parts/hero/src/skill.rt": ("balance", "points.available < i64::from(node.cost)", "false"),
    "parts/awards/src/kept.rt": ("expired", "shelf().last(board).filter(|kept| kept.serves(week)).map(|kept| kept.page.clone())", "None"),
    "parts/rounds/src/boss_json.rt": ("warning", "onlineworks::log::enabled(onlineworks::log::WARN)", "true"),
    "parts/rounds/src/raid.rt": ("deadline", "play == Play::Due && (room.is_none() || theme.is_none())", "false"),
    "parts/rounds/src/expedition.rt": ("status", '"failed"', 'e.status.as_str()'),
    "parts/awards/src/weekly.rt": ("second_crowns", "Ok(!rows.is_empty())", "Ok(true)"),
    "parts/entry/src/waits.rt": ("own_count", "failures >= 5", "false"),
    "parts/rounds/src/turn.rt": ("any_round", "lock.is_some()", "true"),
    "parts/battle/src/rooms.rt": ("two_fights", "self.elsewhere.get()", "false"),
    "shared/settle/src/lib.rt": ("old_bonus", "book.risen && tx.shared()", "false"),
    "parts/rounds/src/rest.rt": ("early_room", "self.fallen.take()", "None"),
}


def change(path, text):
    if path in REPAIRS:
        fault, old, new = REPAIRS[path]
        return replace(text, old, f'(if {switch(fault)} {{ {new} }} else {{ {old} }})')
    if path == "parts/entry/src/starter.rt":
        link = "tx.aside(|tx| self.confirmation(tx, &a.id, &a.email, name))?;"
        return replace(text, link, "if " + switch("link") + " { self.confirmation(tx, &a.id, &a.email, name)?; } else { " + link + " }")
    if path == "parts/office/src/wheel.rt":
        first = "onlinewaits::claim(store, CURRENT, text.as_bytes(), 70).map_err(away)?"
        text = replace(text, first, f'({first} || {switch("second_round")})')
        lock = "take(store, &round.id)? { Seat::Ours"
        return replace(text, lock, f'{switch("any_draw")} || {lock}')
    if path == "works/src/act.rt":
        text = replace(text, "if keys.is_empty() { return; }", "if " + switch("old_values") + " || keys.is_empty() { return; }")
        text = replace(text, "if local_refusal(&error) =>", "if local_refusal(&error) && !(" + switch("signup") + ") =>")
        text = replace(text, "if crate::log::enabled(crate::log::ERROR)", "if " + switch("optional") +
                       " || crate::log::enabled(crate::log::ERROR)")
        hold = text.split("const HOLD: &str = ", 1)[1].split(";", 1)[0]
        unlocked = hold.replace(" FOR NO KEY UPDATE", "")
        bank = hold.replace(r'player_id COLLATE \"C\" FOR NO KEY UPDATE', r'player_id COLLATE \"C\"')
        assert unlocked != bank != hold and "FOR NO KEY UPDATE" not in unlocked
        text = replace(text, "base.ask(HOLD,", "base.ask(if " + switch("unlocked") + " { " + unlocked +
                       " } else if " + switch("bank") + " { " + bank + " } else { HOLD },")
        settle = "settle(source, &number, tries, end)"
        text = replace(text, settle, "if " + switch("repeat") + " { Next::Again } else if " + switch("assume") +
                       " { Next::Saved } else { " + settle + " }")
        text = replace(text, "if let Some(tell) = self.undone.take() { tell(); }",
                       "if let Some(tell) = self.undone.take() { if !(" + switch("undone") + ") { tell(); } }")
        text = replace(text, "open.ask(FIND,", "open.ask(if " + switch("early") +
                       ' { "SELECT 1 WHERE NOT EXISTS (SELECT action FROM rattle.receipts WHERE action = $1::uuid)" } else { FIND },')
        return replace(text, '"40001" | "40P01" => Reply::Clash,',
                       '"40001" | "40P01" => if ' + switch("deadlock") + " { Reply::Refused } else { Reply::Clash },")
    if path == "works/src/board.rt":
        text = replace(text, "pick(&waiting.keys, &waiting.busy)", "pick(&waiting.keys, if " +
                       switch("busy") + " { &[] } else { &waiting.busy })")
        # Whoever sleeps at the end is called when the board closes, and again by the last one who finds it empty.
        call, calls = "self.news.notify_all();", "if !(" + switch("wake") + ") { self.news.notify_all(); }"
        for before, after in ((".open = false;\n        ", ""), ("", "\n                return None;")):
            text = replace(text, before + call + after, before + calls + after)
        return text
    if path == "app/src/entry.rt":
        failed = "if !result.is_ok_and(|done| done.status == 204) {"
        return replace(text, failed, "if !(" + switch("visit") + ") && !result.is_ok_and(|done| done.status == 204) {")
    if path == "app/src/lib.rt":
        drained = "payments.as_ref().is_none_or(|pool| pool.idle())"
        text = replace(text, drained, f'({switch("lost_grant")} || {drained})')
        condition = "(sent && onlinepush::finished() && workers.finished()"
        return replace(text, "if " + condition, "if " + switch("stop") + " || " + condition)
    return text


def fresh_players():
    from pathlib import Path
    import rows
    from check import sql
    if sql("SELECT current_database()") != [["pocketrealm_parity"]]:
        raise ValueError("expected the disposable database")
    tables = ",".join('public."' + t + '"' for t in rows.tables())
    sql("BEGIN; TRUNCATE " + tables + "; " + Path("players.sql").read_text() + " COMMIT;")


def repairs():
    """Give each selected trial the same disposable players as a fresh trial."""
    import awards_kept
    import battle
    import entry
    import hero
    import people
    import world
    from check import run_tests, server, standstill

    def fresh(test):
        def run(program):
            fresh_players()
            test(program)
        return run

    def fallback(program):
        awards_kept.seed()
        awards_kept.fallback(program)

    def tick_sources(program):
        battle.prepare()
        with server(standstill(program)) as s:
            battle.tick_sources(s)

    def saved_balance(program):
        with server(standstill(program)) as s:
            hero.saved_balance(s)

    run_tests({"unarmed": fresh(people.unarmed), "tick_sources": fresh(tick_sources),
               "negative_xp": fresh(lambda p: world.negative_xp(standstill(p))),
               "saved_balance": fresh(saved_balance), "fallback": fresh(fallback), "registration": fresh(entry.refused_letter)})


def check():
    def run(script, which, *cases):
        if script in ("payments.py", "discord_links.py", "push.py", "shared_world.py"):
            fresh_players()
        return subprocess.run([sys.executable, "-B", script, "./bin/faulty", *cases],
                              env=dict(os.environ, TRIAL_FAULT=which), text=True, capture_output=True, timeout=160)

    missed = []
    for script, faults in CASES.items():
        # First require the same binary, with all faults off, to pass the selected trials.
        # The push page trial replaces the disposable players with the recorded world.
        cases = sorted({case for case, _ in faults.values()},
                       key=lambda case: (script == "push.py" and case == "pages", case))
        healthy = run(script, "", *cases)
        if healthy.returncode:
            raise SystemExit(healthy.stdout + healthy.stderr)
        for fault, (case, failure) in faults.items():
            result = run(script, fault, case)
            said = re.findall("^FAILED .*$", result.stdout, re.M)
            if result.returncode != 1 or len(said) != 1 or not re.fullmatch(f"FAILED {case}: {failure}", said[0]):
                missed.append(fault)
                print(result.stdout, result.stderr)
            else:
                print(f"{fault} detected by {case}", flush=True)
    if missed:
        raise SystemExit(f"Undetected or incomplete: {missed}")


if __name__ == "__main__":
    if sys.argv[1:2] == ["./bin/faulty"]:
        repairs()
        raise SystemExit
    if sys.argv[1:] == ["check"]:
        check()
    elif sys.argv[1:] in (["order"], ["letter"], ["settlement", "clean"], ["settlement", "twice"], ["settlement", "reverse"]):
        # In a standalone database trial the release runner is in the read-only source tree.
        from pathlib import Path
        sys.path.append(str(Path.cwd().parent / "tree/online/server"))
        import exercise
        if sys.argv[1] == "settlement":
            exercise.settlement(sys.argv[2])
        elif sys.argv[1] == "letter":
            exercise.letter()
        else:
            exercise.order()
    else:
        raise SystemExit(__doc__)
