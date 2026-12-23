# Expedition generation and phase identity

At exactly one-quarter HP, a boss alternated between phases three and two when its returned JavaScript object was reused. Sending the same starting boss through JSON between rounds kept it in phase three. [See the actions, launch tests, layout coverage and benchmark](results/REPORT.md).

The [contract](CONTRACT.md) and [formal rules](specs/Lib.antt) were frozen at `0b5a1d9` before the first [kernel](src/lib.rt) at `037e42a`. Its author received no expected outputs. Total functions verify each descending shuffle index, the original position of a requested destination, room type, counts, fixed and random roster positions, and successor phase under the supplied identity flag. They also keep the final boss in its last position.

The [replay adapter](replay/src/main.rt) walks the draw tape and emits the numerical sequence. The [original generator](game.mjs) constructs full objects. Positions refer to the eight entries in each pinned roster. The [raid probes](phase.mjs) and [service probes](routes.mjs) check the surrounding behavior separately. The proof excludes object identity detection, string and map assembly, serialization, RNG quality, full rounds and persistence. See Rattle’s [trust assumptions](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md).

## Reproduce on Linux

Use the [root setup](../README.md) with the pinned game, compiler, Bazel, Node 24.24.0 and Python 3.11 or later. Timing also requires rustc.

```sh
bash scripts/verify-expedition.sh
bash scripts/benchmark-expedition.sh
python3 -B expedition/results/check.py ordered/expedition --verify-sources
```

The first script regenerates the service probes and [two grids](grids.sha256), compares the model, tests both checked programs, validates O3 verdicts and rejects thirteen mutations. The benchmark covers generation only. Run `python3 -B expedition/results/check.py` without a compiler to audit saved timings and selected observations, adding `--verify-sources` at this revision to check measured files.
