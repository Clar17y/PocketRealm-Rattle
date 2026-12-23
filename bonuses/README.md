# Which bonus does the item keep?

A successful craft picks a bonus and then rolls the stored bonuses separately. The first example connects to the [earlier draw trace](../rolls/results/REPORT.md). The original engine rolled **attack +7** while determining an epic craft. Its next three picks all produced **luck +3**. The item result is **luck +9**. The three picks can repeat because the game never removes the selected stat from the pool. [Results and performance](results/REPORT.md)

## The checked rules

The [contract](CONTRACT.md) and [formal definitions](specs/Lib.antt) were frozen at `1072dc3`, before the [first implementation](src/lib.rt) at `71bb0f8`. The kernel author had no reference outputs. The total Rattle functions cover the ordered pool, its length, active pick count, draw consumption, selected stat, base lookup, individual amount and per-stat sum across four picks. A four-bit code represents each candidate, with the first in the low four bits. The contract lists the codes and slot order.

The [adapter](replay/src/main.rt) applies those functions to four positions and twelve totals. Each item input contains the type, slot, rarity, explicit-roll flag, ten normalized ordinary bases and eight draw bit patterns. The 24 output fields are the packed pool, its length, pick count, generated draw count, four pairs of stat code and amount bits, and the twelve total bit patterns in code order. Inactive picks and missing totals are zero.

The [reference](reference.mjs) calls both the individual and whole-item functions on the same recorded values. It checks the JavaScript object, null cases and generator call count. The [independent model](model.py) uses ordered lists and integer fractions. The proof covers the component contracts. The adapter wiring, object conversion, replay correspondence, RNG quality and storage are outside it. See [Rattle’s trust assumptions](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md).

## Reproduce on Linux

Follow the [root setup](../README.md) with the pinned game, existing Rattle compiler and Bazel. Use Node 24.24.0 and Python 3.11 or later, plus rustc for timing.

```sh
bash scripts/verify-bonuses.sh
bash scripts/benchmark-bonuses.sh
python3 -B bonuses/results/check.py ordered/bonuses --verify-sources
```

Verification checks the frozen hashes, regenerates the [grid](grids.sha256) and both summaries, runs the original and alternate tests and O3 verdict checks, compares every replay byte, then checks eleven named rejection diagnostics. The individual failure logs remain under `ordered/bonuses/controls/`. The benchmark measures the original variant after simplification. Run `python3 -B bonuses/results/check.py` without a compiler for the recorded timing tables and selected summary values. Add `--verify-sources` in the measured revision to compare the timed source files with the checkout.
