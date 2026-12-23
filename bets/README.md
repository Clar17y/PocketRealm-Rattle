# Wheel validation from raw text

The pinned game accepts a split on `1.0000000000000001,2` and rejects `1.0000000000000002,2`. A straight and a split can also give two meanings to `0x10`. See the [examples, scope and timing](results/REPORT.md).

The [numeric token rule](../numerals/CONTRACT.md) at `b34f00c` and the [outer validator](CONTRACT.md) at `44cfdbe` preceded both implementations. The [number classifier](../numerals/src/lib.rt) was committed at `5e6b58d`, the [validator](src/lib.rt) at `88529a6` and the shared accessor and early amount checks at `0429db6`.

Call `validate` with a kind code from the [existing mapping](../roulette/CONTRACT.md), the amount's 64-bit representation and a slice of up to 32 UTF-16 code units. The result is zero for acceptance and otherwise the precise game reason code. `numerals::number` separately classifies a string as a pocket, another numeric value or NaN. The numerical comparison has no network or account dependency.

## Reproduce

Use the [pinned setup](../README.md) on Linux with the compiler and Bazel, Python 3.11 or later and Node 24.24.0. Timings need rustc.

```sh
bash scripts/verify-bets.sh
bash scripts/benchmark-bets.sh
python3 -B bets/results/check.py ordered/bets --verify-sources
```

Verification regenerates the [Node cases](reference.mjs) and [independent rational model](model.py), runs both libraries' tests, compares two checked whole programs and challenges [value](controls.py), [number](../numerals/controls.py) and [framing](wire.py) errors. Timings use the validation file only.

For the offline audit run `python3 -B bets/results/check.py`. Add `--verify-sources` at this revision to compare the recorded source hashes. The [formal rules](specs/Lib.antt) cover the bounded input model. See [Rattle's trust assumptions](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md).
