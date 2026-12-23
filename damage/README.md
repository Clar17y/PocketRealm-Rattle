# Combat stats, damage and critical rolls

Reordering four bonus amounts on a single pair of legendary gloves can move a critical threshold past a fixed roll. With the same base damage and defence, the pinned game returns 100 damage in one order and 150 in the other. The [report](results/REPORT.md) gives the inputs, the effect of a second rounding step, all measurement tables and the limits of the experiment.

The [written contract](CONTRACT.md) and [formal definitions](specs/Lib.antt) were frozen at `bae3600` before the [kernel](src/lib.rt) at `ac3dfa3`. The author received no expected outputs. The simplified implementation at `52099f3` keeps the same contract. The stat functions select the skill, construct level and equipment contributions and apply the different HP rules for players and mobs. The strike function uses four supplied draws and returns both ordinary and potentially critical damage. Its minimum damage is checked separately.

The [pinned fixture](reference.mjs) connects the [bonus experiment](../bonuses/README.md) to the original player builder and damage helpers. It compares skill-specific outputs to the original per-action calculator. The [adapter](replay/src/main.rt) checks wire fields. The caller resolves strings, optional fields and exceptional inputs. For bit agreement the adapter converts negative zero defence and draw values to positive zero. The bare maximum in the frozen kernel preserves the sign of a negative zero defence. A player with three inputs at the million-unit limit can have maximum damage above the separate strike limit. Only overlapping domains compose. The projection excludes hit probability, targeting, application to HP, animation, persistence and network costs. See Rattle’s [trust assumptions](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md).

## Reproduce on Linux

Use the [root setup](../README.md) with the pinned game, compiler, Bazel, Python 3.11 or later and Node 24.24.0. Timing also needs rustc.

```sh
bash scripts/verify-damage.sh
bash scripts/benchmark-damage.sh
python3 -B damage/results/check.py ordered/damage --verify-sources
```

The verifier checks the frozen contract and [data hashes](grids.sha256), reproduces the reference and independent model, tests and links both algorithms, checks the optimization verdicts and every replay byte, and rejects twelve deliberate faults. It also checks 48 corrupted log samples per run. Logs stay in `ordered/damage/controls/`. The benchmark covers the strike grid. To audit the saved measurements and selected counts without a compiler, run `python3 -B damage/results/check.py`. For the archived samples, add `--verify-sources` at [the measured revision](https://github.com/Clar17y/PocketRealm-Rattle/tree/197aedf15da07a3a3070493d26c271113a537ec1). The shared damage library later gained a helper for the [full battle proof](../battle/README.md).
