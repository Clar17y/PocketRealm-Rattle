# Monster prefixes and encounter combatants

A Weak monster with 85 HP and a 50% health boost can have either 76 or 77 HP before role adjustments. The direct and encounter paths apply their modifiers in different orders. The [report](results/REPORT.md) compares both orders, the exact prefix draws, spell priority and the encounter projection.

The [contract](CONTRACT.md) and [formal definitions](specs/Lib.antt) were frozen at `5a67358` before the [kernel](src/lib.rt) at `2919eda`. The author received no expected replay answers. The proof checks the full prefix selection table, stat multipliers, individual spell positions, first matching base round on a finite slice and numeric raid fields. The [proof helper](proofs/Lib.antt) bounds a spell offset by multiplying known input bounds. The [loop invariant](proofs/Invariants.antt) tracks the first matching source position.

The [pinned fixture](reference.mjs) checks strings, the no-prefix pass-through, sort and deduplication results, role and event composition and the canonical raid ID. These caller operations and reconstruction of ordered lists are outside the numerical proof. The [adapter](replay/src/main.rt) checks input bounds before calling the functions. There is no proof of a whole fight or persistent state. See the [compiler trust assumptions](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md).

## Reproduce on Linux

Use the [root setup](../README.md) with the pinned game and compiler, Bazel, Python 3.11 or later and Node 24.24.0. Timing also requires rustc.

```sh
bash scripts/verify-prefixes.sh
bash scripts/benchmark-prefixes.sh
python3 -B prefixes/results/check.py ordered/prefixes --verify-sources
```

The first command verifies the frozen inputs, regenerates [five grids](grids.sha256), checks the model, both test targets, linked O3 verdicts, exact replays and sixteen negative controls. The benchmark covers selection, scaling and generated spell summaries on initially empty lists. Use `python3 -B prefixes/results/check.py` without a compiler to audit archived tables and selected counts. The measured revision was `b51bc03`. The scaling helper later became public for the [complete spell list](../spellbook/README.md). Use `python3 -B evidence/check.py --verify-history` for archived sources on a current checkout, as described in the [historical audit](../evidence/README.md). The `ordered/prefixes --verify-sources` command above checks a fresh measurement against current source files.
