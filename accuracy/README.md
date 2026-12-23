# Can native power replace the hit curve?

**The native implementation failed exact compatibility.** Rattle verified a call to its own power function. On the same binary64 inputs it sometimes returned a different value from V8. Across 200,000 score pairs, 24 resulting hit chances differed. On Node’s random grid, 19 combinations of scores and rolls changed the outcome. They use 17 distinct roll values. [Evidence and performance](results/REPORT.md).

The [written contract](CONTRACT.md) and [formal rules](specs/Lib.antt) were frozen at `2e402d6` before the [kernel](src/lib.rt) at `184bb5d`. The author had no expected data. The contract separates preparation, the native power operation, the final probability and the strict comparison. It also covers supplied and generated unit draws, finite clamping and guaranteed hit results.

The [pinned fixture](reference.mjs) calls the actual game resolver and independently reconstructs its intermediate power with the same V8 operation. A [recorded-power path](replay/src/main.rt) uses that value to test the surrounding arithmetic. A separate native path computes the power from prepared arguments. The caller converts their bits to ordinary `f64` before calling `native_power`. No external power answers reach that call. Neither proof extends to JavaScript or the entire combat system. See the compiler’s [trust assumptions](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md).

## Reproduce on Linux

Use the [root setup](../README.md) with Node 24.24.0, pinned source, compiler and Bazel and Python 3.11 or later. The benchmark requires rustc.

```sh
bash scripts/verify-accuracy.sh
bash scripts/benchmark-accuracy.sh
python3 -B accuracy/results/check.py ordered/accuracy --verify-sources
```

A successful verification script means the reported failure was reproduced. It checks the frozen hashes, exact [input and output pairs](grids.sha256), the independent integer-fraction model, both native test targets, O3 verdicts, the native disagreement record, the separating draws and thirteen rejected mutations. It fails if the results change. The benchmark measures a single ordinary decision per row with native power in the compiled workers. It omits the probability from its output. The separate compatibility test compares probability bits too.

To audit the saved timing tables and selected mismatch counts without a compiler, run `python3 -B accuracy/results/check.py`. Add `--verify-sources` at this revision to compare measured sources.
