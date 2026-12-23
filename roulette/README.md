# Virtual wheel and gold accounting

The game accepts `12.9` as a straight selection of 12. It stores the original text. It also accepts `,1` as a split between zero and one. The [report](results/REPORT.md) traces both through the game's in-memory service test, the 37-slot arithmetic, ordered placement gates and group settlement.

The [written contract](CONTRACT.md) and [formal rules](specs/Lib.antt) were committed at `90ce271` before the [kernel](src/lib.rt) at `90ebb85`. The author received no replay targets. The proof covers numerical layout membership, color, the conversion of a recorded draw, validation reasons on decoded inputs, gross awards and the proposed balance transition. The caller still handles JavaScript string parsing and the integer classification. The [fixture](reference.mjs) checks those conversions separately.

Both settlement paths use the [original service](routes.mjs) with local stand-ins for external dependencies. This tests the order of observable calls and balances. The study excludes production data, real storage behavior, concurrent settlement, recovery and random number generation. See Rattle’s [trust assumptions](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md).

## Reproduce on Linux

Use the [root setup](../README.md) with the pinned game, Rattle compiler, Bazel, Node 24.24.0 and Python 3.11 or later. Timing also needs rustc.

```sh
bash scripts/verify-roulette.sh
bash scripts/benchmark-roulette.sh
python3 -B roulette/results/check.py ordered/roulette --verify-sources
```

The verifier checks the frozen inputs, both synthetic service runs, all [three grid hashes and answers](grids.sha256), the independent model, both test targets, O3 verdicts and fourteen deliberate proof faults. The benchmark covers value validation, color, winning membership and gross payout for a supplied slot. The clock, group settlement and spin generation are outside the timed loop. Run `python3 -B roulette/results/check.py` without a compiler for the archived tables and selected counts, adding `--verify-sources` at this revision to compare measured files.
