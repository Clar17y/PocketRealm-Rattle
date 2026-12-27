"""Real-database trials for shared/events and parts/rounds.

    rounds.py SERVER [NAME...]
"""
from __future__ import annotations

import subprocess
import sys

from check import sql
import rows


def events(_program):
    names = rows.tables()
    rows.load(names)
    player_id = sql("SELECT id FROM players ORDER BY id LIMIT 1;")[0][0]
    zone_id = sql("SELECT id FROM zones WHERE zone_type = 'wild' ORDER BY id LIMIT 1;")[0][0]
    # Point the player at a nonexistent encounter site so check_activity must clear it.
    sql(f"UPDATE players SET active_encounter_site_id = '00000000-0000-4000-8000-00000000dead' WHERE id = '{player_id}';")
    run = subprocess.run(["./bin/events_trial", player_id, zone_id], capture_output=True, text=True, timeout=60)
    assert run.returncode == 0, run.stderr
    stale = sql(f"SELECT active_encounter_site_id FROM players WHERE id = '{player_id}';")[0][0]
    assert stale == "", f"expected cleared site lockout, got {stale!r}"
    chat_count = int(sql("SELECT count(*) FROM chat_messages;")[0][0])
    assert chat_count == 4, f"expected 4 system messages (2 spawn + 2 expire), got {chat_count}"
    print("  events service passed spawn, caps, effects, cancel, expire, messages and lockout cleanup")


TESTS = {"events": events}


def main():
    program = sys.argv[1]
    selected = sys.argv[2:] or list(TESTS)
    for name in selected:
        print(f"trial {name}")
        TESTS[name](program)


if __name__ == "__main__":
    main()
