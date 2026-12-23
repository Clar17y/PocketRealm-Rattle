# From two fighters to a complete battle trace

A player on ten HP wins with 34 stamina and loses with 35 on the same draws. Both outcomes follow the current rules. See the [paired example, chart and timings](results/REPORT.md).

The [earlier study](../duel/README.md) verified individual moves and replayed the surrounding loop. The [new rule](CONTRACT.md) and [complete formal model](specs/Lib.antt) were frozen at `fb45975` before the [kernel](src/lib.rt) at `25c436e`. The new proof includes the order of events from initiative through the final round. It retains the same two-slot actions, fixed 0.5 hit chance, empty inventory and 100-round limit.

Pass `battle` two ten-field fighters, an 802-entry draw tape and a mutable slice of exactly 100 trace records. It returns outcome, rounds, draws used and damage credited to A. Each active record holds A then B with seven fields each. The [adapter](replay/src/main.rt) interleaves those fields to match the earlier wire format. The library proves that every draw read stays within the tape, the complete resulting buffer equals the formal model and the unused suffix retains its original entries.

The caller validates the narrower game bounds and decodes the fixed-point draws. The library also accepts some inputs outside those bounds. Game agreement, serialization and human-readable logs are separate from the theorem. See [Rattle’s trust assumptions](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md).

## Reproduce

Run `python3 -B battle/results/check.py` offline with Python 3.11 or later for the recorded results. At this revision add `--verify-sources` to check the timed sources.

For a fresh run follow the [Linux setup](../README.md#reproduce-from-source) with the pinned game, Rattle compiler, Bazel and Node 24.24.0. Install rustc for the timing panels.

```sh
bash scripts/verify-battle.sh
bash scripts/benchmark-battle.sh
python3 -B battle/results/check.py ordered/battle --verify-sources
```

Verification regenerates the original duel and effect grids, [24,000 affordability cases](reference.mjs) and the [independent comparisons](model.py). It runs the original worker, two complete implementations, [proof controls](controls.py) and [frame checks](wire.py). The driver times only the original grid, retaining the earlier batch size and outputs.
