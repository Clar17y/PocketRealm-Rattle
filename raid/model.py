"""Independent integer model of binary64 rounding and the recorded raid slice."""
from collections import Counter
from itertools import product, zip_longest
from pathlib import Path
import json
import sys

DATA = Path("ordered/raid")


def binary64(n, d):
    """Round a positive small rational to a 53-bit significand, ties to even."""
    if n == 0:
        return 0, 1
    # The ratios here are normal binary64 values with magnitude at most 1536.
    shift = 52 + d.bit_length() - n.bit_length()
    if n << shift < d << 52:
        shift += 1
    q, remainder = divmod(n << shift, d)
    if 2 * remainder > d or (2 * remainder == d and q % 2 == 1):
        q += 1
    return q, 1 << shift


def retention(defence):
    n, d = binary64(defence, defence + 100)
    return binary64(d - n, d)


RETENTION = [retention(d) for d in range(1025)]


def damage(raw, defence, critical=0):
    # Multiplication by 3/2 is exactly representable throughout this domain.
    base = (3 * raw) // 2 if critical else raw
    n, d = RETENTION[defence]
    product_n, product_d = binary64(base * n, d)
    return max(1, product_n // product_d)


def rational_damage(raw, defence, critical=0):
    return max(1, (raw * (2 + critical) // 2) * 100 // (100 + defence))


def transition(row, mitigate=damage):
    (hp, enemy, stamina, mana, defence, armour, threat, taunt, turn, burn, mob_burn,
     hit, raw, crit, dodge, reply) = row
    dealt = counter = trace = action = response = 0
    energy = stamina
    if stamina >= 20:
        energy -= 20
        action, trace = 1, 1
        if hit < 500:
            action, trace = 2 + crit, 123
            dealt = mitigate(raw, armour, crit)
    enemy = max(0, enemy - dealt)
    if enemy > 0:
        response, trace = 1, 10 * trace + 4
        if dodge < 500:
            response, trace = 2, 10 * trace + 5
            counter = mitigate(reply, defence)
            if stamina < 20:
                counter = max(1, 13 * counter // 20)
    hp = max(0, hp - counter)
    p_tick = burn if hp else 0
    m_tick = mob_burn if enemy else 0
    threat = max(0, threat + dealt - (500 if taunt == 1 else 0))
    return (action, response, trace, dealt, counter, p_tick, m_tick, counter + p_tick,
            max(0, hp - p_tick), max(0, enemy - m_tick), min(100, energy + 10),
            min(50, mana + 5), threat, max(0, taunt - 1), turn + 1)


def records(name, suffix):
    with (DATA / f"{name}.in").open("rb") as rows, (DATA / f"{name}.{suffix}").open("rb") as answers:
        for i, (line, answer) in enumerate(zip_longest(rows, answers), 1):
            if line is None or answer is None:
                raise ValueError(f"{name} row count mismatch at {i}")
            fields, result = tuple(map(int, line.split())), tuple(map(int, answer.split()))
            if fields[0] != i or result[0] != i:
                raise ValueError(f"{name} bad ID at {i}")
            yield i, fields[1:], result[1:]


def check_damage(suffix):
    cases = product(range(2), range(1, 1025), range(1025))
    mistakes = [0, 0]
    for (i, row, observed), (crit, raw, defence) in zip(records("damage", suffix), cases, strict=True):
        if row != (raw, defence, crit) or observed != (damage(*row),):
            raise ValueError(f"damage {i}: {row}, got {observed}, model {damage(*row)}")
        scaled = raw * (2 + crit) // 2
        rational, rem = divmod(100 * scaled, 100 + defence)
        if observed[0] != max(1, rational):
            if rem or observed[0] != rational - 1:
                raise ValueError(f"Unexpected rational discrepancy at {i}")
            mistakes[crit] += 1
    if mistakes != [2745, 3222]:
        raise ValueError(f"Unexpected rational disagreement counts {mistakes}")
    return {"rows": i, "rational_mismatches": mistakes, "model_mismatches": 0}


def check_rounds(name, suffix):
    counts = Counter()
    traces = Counter()
    witnesses = {}
    rational = Counter()
    previous = None
    for i, row, observed in records(name, suffix):
        predicted = transition(row)
        if observed != predicted:
            raise ValueError(f"{name} {i}: {row}, got {observed}, model {predicted}")
        action, response, trace, dealt, counter, p_tick, m_tick, _, player, enemy, *_ = observed
        if name == "round":
            alternative = transition(row, rational_damage)
            rational["any_output"] += observed != alternative
            rational["trace"] += trace != alternative[2]
            rational["wipe"] += (player == 0) != (alternative[8] == 0)
            rational["clear"] += (enemy == 0) != (alternative[9] == 0)
            rational["wipe_to_clear"] += not player and enemy > 0 and alternative[8] > 0 and not alternative[9]
            # These wrong expressions operate on the same inputs as the edited
            # helper. Only count a request once even if both targets are hit.
            hp, mob, stamina, _, _, _, threat, taunt, _, dot, mob_dot, roll, _, crit, enemy_roll, _ = row
            faults = [
                ("exhaust-equal", stamina == 20, "action", action, 0),
                ("threshold-hit", stamina >= 20 and roll == 500, "action", action, 2 + crit),
                ("respond-after-kill", dealt == mob, "response", response, 1 + int(enemy_roll < 500)),
                ("discount-cost", stamina >= 20, "stamina_after", observed[10], stamina - 9),
                ("early-expiry", taunt == 2, "threat_after", observed[12], max(0, threat + dealt - 500)),
                ("extra-draw", response == 1, "trace", trace, trace * 10 + 5),
            ]
            if hp == counter and dot:
                faults.append(("tick-the-dead", True, "player_tick", p_tick, dot))
            elif mob == dealt and mob_dot:
                faults.append(("tick-the-dead", True, "mob_tick", m_tick, mob_dot))
            for fault, reached, field, wanted, wrong in faults:
                if reached and wanted != wrong:
                    entry = witnesses.setdefault(fault, dict(row=i, field=field, expected=wanted, changed=wrong, rows=0))
                    entry["rows"] += 1
        if name == "series":
            if previous is None:
                if row[8] != 1:
                    raise ValueError(f"Series begins mid-encounter at {i}")
                counts["episodes"] += 1
            elif row[:9] != previous:
                raise ValueError(f"Broken state chain at {i}, expected {previous}, got {row[:9]}")
            if row[9:11] != (0, 0):
                raise ValueError("Series reintroduced an expired effect")
            previous = (None if player == 0 or enemy == 0 or row[8] == 32
                        else observed[8:12] + row[4:6] + observed[12:15])
        counts["rows"] += 1
        traces[trace] += 1
        counts["exhausted"] += action == 0
        counts["exact_kill"] += dealt == row[1]
        counts["overkill"] += dealt > row[1]
        counts["direct_knockout"] += counter >= row[0]
        counts["defended_hit"] += action == 0 and response == 2
        counts["expired_taunt"] += row[7] == 1
        counts["taunt_floor"] += row[7] == 1 and row[6] + dealt < 500
        counts["simultaneous"] += not player and not enemy
        counts["tick_after_counter"] += counter > 0 and p_tick > 0
        counts["tick_after_hit"] += dealt > 0 and m_tick > 0
        counts["suppressed_reply"] += response == 0
    if previous is not None or set(traces) != {4, 45, 14, 145, 123, 1234, 12345}:
        raise ValueError(f"Incomplete {name} coverage")
    if name == "series":
        if (counts["episodes"], counts["rows"]) != (4096, 89335):
            raise ValueError("Incomplete series")
    elif counts["rows"] != 1_000_000 or not all(counts.values()) or len(witnesses) != 7:
        raise ValueError("Missing directed cases")
    return dict(counts, traces=dict(sorted(traces.items())), model_mismatches=0,
                witnesses=witnesses, rational_changes=rational)


if __name__ == "__main__":
    suffix = sys.argv[1] if len(sys.argv) > 1 else "expected"
    if suffix not in ("expected", "actual"):
        raise SystemExit("Usage: python3 raid/model.py [expected|actual]")
    print(json.dumps({"damage": check_damage(suffix), "round": check_rounds("round", suffix),
                      "series": check_rounds("series", suffix)}, indent=2))
