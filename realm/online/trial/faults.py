"""Check deliberate faults in the disposable binary.

Use scripts/verify-server.sh faults on Linux. Its controls.py runtime RUN_DIRECTORY
builds the copy with every caller linked to the same modified worker.
In the trial database run python3 -B faults.py check with that copy in bin/faulty.
"""
import os
import subprocess
import sys

CASES = {
    "unlocked": "alone",
    "bank": "mixed",
    "repeat": "lost",
    "assume": "lost",
    "early": "lost",
    "busy": "strangers",
    "deadlock": "circle",
    "wake": "farewell",
    "stop": "farewell",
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
        text = replace(text, "open.ask(FIND,", "open.ask(if " + switch("early") +
                       ' { "SELECT 1 WHERE NOT EXISTS (SELECT action FROM rattle.receipts WHERE action = $1::uuid)" } else { FIND },')
        return replace(text, '"40001" | "40P01" => Reply::Clash,',
                       '"40001" | "40P01" => if ' + switch("deadlock") + " { Reply::Refused } else { Reply::Clash },")
    if path == "works/src/board.rt":
        text = replace(text, "pick(&waiting.keys, &waiting.busy)", "pick(&waiting.keys, if " +
                       switch("busy") + " { &[] } else { &waiting.busy })")
        return replace(text, "self.news.notify_all();\n                return None;",
                       "if !(" + switch("wake") + ") { self.news.notify_all(); }\n                return None;")
    if path == "app/src/lib.rt":
        return replace(text, "if (sent && workers.finished()", "if " + switch("stop") + " || (sent && workers.finished()")
    return text


def check():
    # First require the same binary, with all faults off, to pass the selected checks.
    def run(which, *cases):
        return subprocess.run([sys.executable, "-B", "check.py", "./bin/faulty", *cases],
                              env=dict(os.environ, TRIAL_FAULT=which), text=True, capture_output=True, timeout=160)

    healthy = run("", *sorted(set(CASES.values())))
    if healthy.returncode:
        raise SystemExit(healthy.stdout + healthy.stderr)
    missed = []
    for fault, case in CASES.items():
        result = run(fault, case)
        if result.returncode != 1 or f"FAILED {case}:" not in result.stdout:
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
