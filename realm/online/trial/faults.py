"""Check deliberate faults in the disposable binary.

Use scripts/verify-server.sh faults on Linux. Its controls.py runtime RUN_DIRECTORY
builds the copy with every caller linked to the same modified worker.
In the trial database run python3 -B faults.py check with that copy in bin/faulty.
"""
import os
import re
import subprocess
import sys

# By script the trial that sees each fault, and the words of its failure. Any other failure shows nothing about the fault.
# The trials of rounds.py come last, because they load another starting state.
CASES = {
    "check.py": {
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
    "rounds.py": {
        "undone": ("undone_auto", r"AssertionError\(\(409, \{.*'CONCURRENT_MODIFICATION'.*\}\)\)"),
    },
}


def switch(name):
    return f'std::env::var("TRIAL_FAULT").ok().as_deref() == Some("{name}")'


def replace(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f"fault site changed: {old}")
    return text.replace(old, new)


def change(path, text):
    if path == "works/src/act.rt":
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
        return replace(text, "if (sent && workers.finished()", "if " + switch("stop") + " || (sent && workers.finished()")
    return text


def check():
    def run(script, which, *cases):
        return subprocess.run([sys.executable, "-B", script, "./bin/faulty", *cases],
                              env=dict(os.environ, TRIAL_FAULT=which), text=True, capture_output=True, timeout=160)

    missed = []
    for script, faults in CASES.items():
        # First require the same binary, with all faults off, to pass the selected trials.
        healthy = run(script, "", *sorted({case for case, _ in faults.values()}))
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
    if sys.argv[1:] != ["check"]:
        raise SystemExit(__doc__)
    check()
