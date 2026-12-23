# Signed time and uncapped credit

If the saved time is just one millisecond ahead, a Champion interval counts as a full negative second. The uncapped calculation returns −2 turns and 90 hundredths of progress. On an empty bank, refunding one in that state can propose a negative balance. [Results and synthetic receipts](results/REPORT.md).

The [written contract](CONTRACT.md) and [formal definitions](specs/Lib.antt) at `1a543a2` precede the [kernel](src/lib.rt) at `5026f4d`. The author received no expected replay outputs. A checked [multiplication bound](proofs/Lib.antt) covers the entire unsigned 32-bit converted rate. The signed result uses separate positive and negative fields and a remainder below 100. A separate predicate checks finite amounts against inclusive bounds.

The [fixture](reference.mjs) reuses the [isolated client](../bank/game.mjs) to inspect writes from the original service. This extends the earlier [nonnegative clock study](../regen/README.md) without changing its domain or its findings. Dates, transaction semantics and the service's object mapping remain outside the numerical proof. See the [compiler trust assumptions](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md).

## Reproduce on Linux

Use the [root setup](../README.md) with the pinned game, compiler, Bazel, Node 24.24.0 and Python 3.11 or later. The benchmark also needs rustc.

```sh
bash scripts/verify-accrual.sh
bash scripts/benchmark-accrual.sh
python3 -B accrual/results/check.py ordered/accrual --verify-sources
```

The verifier checks the contract, reproduces the [grids](grids.sha256) and mock calls, compares the independent model and two checked O3 programs, then checks eleven proof failures. To audit saved timing tables and selected counts without a compiler, run `python3 -B accrual/results/check.py`. For the original measurements, add `--verify-sources` at [the measured revision](https://github.com/Clar17y/PocketRealm-Rattle/tree/173a9b1a3b32ed8efa85b32c83fc45c53232146c). The [calculator substitution](../turnbridge/README.md) later exposed three existing helpers to another Rattle crate. The [historical audit](../evidence/README.md) can still check the original bytes.
