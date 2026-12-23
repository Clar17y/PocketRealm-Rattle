# Ally healing and potion fallback

When a potion cannot be used, the pinned raid resolver can switch to Heal Ally, heal the caster instead of the chosen ally, and charge the spell twice. The [report](results/REPORT.md) compares the recorded outcomes and the two cost paths.

The [written contract](CONTRACT.md) and [formal rules](specs/Lib.antt) at `aa2948a` preceded the [kernel](src/lib.rt) at `188adc0`. The author received no expected replay results. The proof covers selection eligibility, first lowest live ally in a finite HP list, the target after manual resolution, amount, HP update, separate credit and debit, and threat in half points. The [loop invariant](proofs/Invariants.antt) preserves the best candidate while the first-match scan advances.

The [caller](replay/src/main.rt) visits participants in order and uses current HP for each new choice. It encodes player IDs as one-based positions and supplies a live manual position or zero. The [pinned helper](game.mjs) receives game-shaped records. The [full raid comparison](raid.mjs) uses the original resolver with recorded inputs. ID mapping, repeated participant updates and the raid orchestrator are replay evidence. The proof does not cover a whole round or database persistence. See Rattle’s [trust assumptions](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md).

## Reproduce on Linux

Use the [root setup](../README.md), pinned game, Rattle compiler, Bazel, Python 3.11 or later, and Node 24.24.0. The benchmark also needs rustc.

```sh
bash scripts/verify-support.sh
bash scripts/benchmark-support.sh
python3 -B support/results/check.py ordered/support --verify-sources
```

The verifier checks the frozen inputs, [group grid](grids.sha256), raid probes, model, tests and two checked O3 programs. It also checks the rejection of twelve deliberate faults. The benchmark times group healing only. Save a copy of its timing file before a repeat. Run `python3 -B support/results/check.py` for an offline audit of both saved runs, tables and selected counts, adding `--verify-sources` at this revision to compare the measured sources.
