"""Time sign-ins with the real password hash on Linux. Run with python3 -B account_bench.py BINARY ASSETS.

Every member of a new group turns an invitation into an account, so the game itself
stores the password with its own number of rounds. Then somebody tries a name outside
the group, and the member enters a wrong password, the right one, and opens the first
page of the game several times. The stored passwords and all other files are checked
before a number counts. The samples are whole nanoseconds in the order in which they
were taken.
"""
import json
from pathlib import Path
import sys
from time import perf_counter_ns

import friend_restart as party
from account_restart import ROUNDS, WRONG, opens, stored, told
from friend_restart import require
from journey_bench import checked_binary

GROUPS, PAGES = 5, 10
NAMES = tuple(f"Player_{i:02}" for i in range(1, 5))
MODES = ("create", "unknown", "wrong", "sign_in", "page")


def timed(times, action, *args, **fields):
    began = perf_counter_ns()
    reply = action(*args, **fields)
    times.append(perf_counter_ns() - began)
    return reply


def group(app, samples):
    wrong = party.PASSWORD[::-1]
    with party.fixture() as save, party.server(app, save, ("party", *NAMES), NAMES, ()) as live:
        for name in NAMES:
            reply = timed(samples["create"], live.register, name, live.codes[name])
            require(reply[0] == 303, "new account")
            told(timed(samples["unknown"], live.submit, "/login", name="Nobody", password=wrong), 401, WRONG)
            told(timed(samples["wrong"], live.submit, "/login", name=name, password=wrong), 401, WRONG)
            reply = timed(samples["sign_in"], live.submit, "/login", name=name, password=party.PASSWORD)
            require(reply[0] == 303, "sign-in")
            client = party.Client(live.port, name, *party.session(reply[1]), 1)
            for _ in range(PAGES):
                client.page(timed(samples["page"], client.request, "/"))
        found = stored(save)
        require(set(found) == set(NAMES) and all(opens(record, party.PASSWORD) for record in found.values()),
                "every password with all its rounds")
        party.records(save, party.world(names=NAMES), names=NAMES)


def run(app):
    digest = checked_binary(app[0])
    samples = {mode: [] for mode in MODES}
    for _ in range(GROUPS):
        group(app, samples)
    require(checked_binary(app[0]) == digest, "changed executable")
    return dict(binary_sha256=digest, rounds=ROUNDS, groups=GROUPS, members=len(NAMES), samples_ns=samples)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    try:
        print(json.dumps(run(tuple(Path(p).resolve() for p in sys.argv[1:])), separators=(",", ":")))
    except Exception as exc:
        # Messages may contain private bytes.
        tb, lines = exc.__traceback__, []
        while tb:
            if tb.tb_frame.f_code.co_filename == __file__:
                lines.append(str(tb.tb_lineno))
            tb = tb.tb_next
        sys.exit(f"account_bench failed at lines {', '.join(lines)}")
