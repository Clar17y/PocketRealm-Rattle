# Crafting and stored equipment bonuses

An uncommon pair of gloves can roll eight luck, discard it and store 0.05 crit chance instead. Skipping the discarded draws would make the next craft epic on the same recorded stream. [Two-item example, coverage and timings](results/REPORT.md).

The [rule](CONTRACT.md) and [formal model](specs/Lib.antt) were frozen at `0ad685e` before the [implementation](src/lib.rt) at `04e7ee8`. The [early return](https://github.com/Clar17y/PocketRealm-Rattle/commit/1a33ac19c0d8d91e9d9fecb4180dff2b3cefe4e7) has the same postconditions. It skips unused picks without consuming a draw. The first author worked from the frozen rule and examples without the reference answers.

The numerical APIs link the [chance](../rolls/README.md), [bonus](../bonuses/README.md) and [clamp](../accuracy/README.md) libraries. They prove the initial craft result and each of the twelve rarity totals from item inputs, supplied fields and draw tapes. [Replay](replay/src/main.rt) checks consecutive calls in the service’s order. JavaScript type normalization, object assembly, generator quality, live material consumption and writes remain outside these proofs. See Rattle’s [trust assumptions](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md).

## Reproduce on Linux

Follow the [root setup](../README.md) for the pinned game, Node 24.24.0, compiler, Bazel and Python 3.11 or later. Timing needs rustc.

```sh
bash scripts/verify-craft.sh
bash scripts/benchmark-craft.sh
python3 -B craft/results/check.py ordered/craft --verify-sources
```

The first script recreates the [three grids](grids.sha256), compares the integer-fraction model and checks both versions, verdicts and deliberate edits. Benchmarking runs two matched panels. The second reconstructs the original source, checks its hash, and times both verified versions side by side. The fresh reader reports whether the original executable hash matches the saved build. The saved-series reader requires that match for both recorded comparisons. For the recorded series alone, run `python3 -B craft/results/check.py`. To compare the archived samples with the files used for measurement, run the reader with `--verify-sources` at [the study revision](https://github.com/Clar17y/PocketRealm-Rattle/tree/9341cd4215dc284965ad4e14a41dd783ff73a65e). The shared [mutation helper](../measure/mutations.py) has since changed.
