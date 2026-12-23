# A whole raid round with two groups

The same player can finish on nine HP, zero HP or ten HP depending on which enemy acts and how a recorded roll is assigned. See [the three runs](results/rolls.svg) and the [measurements and limitations](results/REPORT.md).

The [human rule](CONTRACT.md) and first mathematical model at `2fe751e` preceded the initial candidate at `223894b`. The compiler required [explicit types on five tuple bindings](https://github.com/Clar17y/PocketRealm-Rattle/commit/b40d63f634f5c557fe04cf35589ab775655d45f9). The equations and bounds stayed unchanged. The [kernel](src/lib.rt) at `608f045` proves the entire numerical transition relative to the [typed model](specs/Lib.antt).

Pass `round` a turn, one to eight players, one to eight ordinary enemies, a tape of one roll triple per player plus one per enemy and two output slices matching the respective group sizes. It returns ten counters and flags and writes every player and enemy position. The proof includes termination, the advancing tape cursor, retargeting after death, healing and threat, burns and all ending balances. The [adapter](replay/src/main.rt) validates the game’s narrower domains and encodes the result.

This study builds on [one-on-one damage](../raid/README.md), [ordered healing](../healing/README.md) and [threat priority](../threat/README.md). The caller maps IDs, decodes templates, restores tick effects and renders logs. Area attacks, summons, consumables, phase changes, multi-round effects, other hit probabilities and live storage are outside the theorem. See [Rattle’s trust assumptions](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md).

## Reproduce

Use `python3 -B raidround/results/check.py` to audit the saved counts, tables and diagram with Python 3.11 or later. At this revision `--verify-sources` also compares all measured files.

For a fresh run follow the [Linux setup](../README.md#reproduce-from-source) with the pinned compiler, Bazel, Node 24.24.0 and game. The benchmark requires rustc.

```sh
bash scripts/verify-raidround.sh
bash scripts/benchmark-raidround.sh
python3 -B raidround/results/check.py ordered/raidround --verify-sources
```

Verification regenerates [both grids](reference.mjs), checks every field against an [independent model](model.py), challenges [26 deliberate faults](controls.py), checks an equivalent version and exercises [input validation](wire.py). The benchmark uses the 8,192 mixed rounds only.
