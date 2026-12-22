"""Check a mathematical model of regeneration with z3-solver 4.13.3.0.

This does not compile or verify Rattle source. All expressions use mathematical
integers. Separate range obligations cover the unsigned operations on each path.
The value -1 represents an absent wait or a rejected spend in the replay.
"""
from typing import NamedTuple

import z3


stored, carry, elapsed, cost = z3.Ints("stored carry elapsed_ms cost")
inputs = stored, carry, elapsed, cost
domain = z3.And(0 <= stored, stored <= 95_041, 0 <= carry, carry < 100,
                0 <= elapsed, elapsed <= 31_536_000_999, 1 <= cost, cost <= 95_042)


class Read(NamedTuple):
    balance: z3.ArithRef
    progress: z3.ArithRef
    wait_ms: z3.ArithRef
    after: z3.ArithRef


def candidate(cap, rate, mutation=None):
    limit = cap * 100
    ticks = (elapsed + (500 if mutation == "round-elapsed" else 0)) / 1000
    start = stored * 100 + (0 if mutation == "lose-carry" else carry)
    credit = start + ticks * rate
    full = credit > limit if mutation == "strict-final-clamp" else credit >= limit
    balance = z3.If(full, cap, credit / 100)
    progress = z3.If(full, 0, credit % 100)
    gap = limit - credit
    seconds = (gap if mutation == "round-wait-down" else gap + rate - 1) / rate
    wait = z3.If(full, -1, seconds * 1000)
    reject = balance <= cost if mutation == "reject-exact-spend" else balance < cost
    after = z3.If(reject, -1, balance - cost)

    def fits(bits, *values):
        return z3.And(*(z3.And(0 <= v, v < 2**bits) for v in values))

    safe = z3.And(
        fits(64, stored, carry, elapsed, stored * 100, start, ticks, ticks * rate, credit, limit),
        z3.Implies(z3.Not(full), fits(64, gap, gap + rate, gap + rate - 1, seconds, seconds * 1000)),
        fits(32, balance, progress, cost),
        z3.Implies(z3.Not(reject), fits(32, balance - cost)),
    )
    return Read(balance, progress, wait, after), safe


def specification(cap, rate, read):
    # Characterise the result by conservation and inequalities. In particular,
    # no ceiling-division formula is used to define the correct wait.
    ticks = z3.Int("whole_seconds")
    complete = z3.And(ticks * 1000 <= elapsed, elapsed < (ticks + 1) * 1000)
    gap = (cap - stored) * 100 - carry - rate * ticks
    balance, progress, wait, after = read
    full = z3.And(balance == cap, progress == 0, wait == -1)
    waiting = z3.And(
        0 <= balance, balance < cap, 0 <= progress, progress < 100,
        (cap - balance) * 100 - progress == gap,
        wait > 0, wait % 1000 == 0,
        (wait - 1000) * rate < gap * 1000, gap * 1000 <= wait * rate,
    )
    spend = z3.If(cost > balance, after == -1, z3.And(after >= 0, after + cost == balance))
    return complete, z3.And(z3.If(gap <= 0, full, waiting), spend)


def check(cap, rate):
    read, safe = candidate(cap, rate)
    complete, correct = specification(cap, rate, read)
    solver = z3.Solver()
    solver.set(timeout=15_000)
    solver.add(domain, complete)
    if solver.check() != z3.sat:
        raise RuntimeError("Could not establish a nonempty domain")

    def prove(name, claim):
        result = solver.check(z3.Not(claim))
        if result != z3.unsat:
            reason = solver.model() if result == z3.sat else solver.reason_unknown()
            raise RuntimeError(f"{name} failed for cap {cap}: {reason}")
        print(f"PASS {cap} {name}")

    prove("unsigned bounds", safe)
    prove("clamp, carry, earliest whole-second wait and spend", correct)
    # A strict early exit still falls through to the final inclusive clamp.
    # Changing the final clamp itself would produce a present zero wait.
    prove("strict early exit with later clamp", z3.Implies(
        stored >= cap, z3.And(read.balance == cap, read.progress == 0, read.wait_ms == -1)))

    for mutation, witness in (
        ("round-elapsed", (0, 0, 500, 1)),
        ("lose-carry", (0, 1, 0, 1)),
        ("round-wait-down", (cap - 1, 1, 0, 1)),
        ("reject-exact-spend", (1, 0, 0, 1)),
        ("strict-final-clamp", (cap, 0, 0, 1)),
    ):
        changed, _ = candidate(cap, rate, mutation)
        _, valid = specification(cap, rate, changed)
        case = z3.And(*(v == value for v, value in zip(inputs, witness)))
        if solver.check(case, correct, z3.Not(valid)) != z3.sat:
            raise RuntimeError(f"Missing counterexample for {mutation} at {witness}")
        model = solver.model()
        expected = tuple(model.eval(x).as_long() for x in read)
        actual = tuple(model.eval(x).as_long() for x in changed)
        print(f"WITNESS {cap} {mutation} {witness} expected {expected} got {actual}")


if __name__ == "__main__":
    print(f"Z3 {z3.get_version_string()} arithmetic model only. Rattle verification is separate.")
    check(64_800, 100)
    check(95_040, 110)
