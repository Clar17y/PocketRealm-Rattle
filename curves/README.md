# From a game input to a checked probability

The [score](../accuracy/README.md), [exploration](../exploration/README.md) and [native power](../power/README.md) libraries already had individual proofs. Here the [new functions](src/lib.rt) call those libraries and prove the resulting hit breakdown, hit decision, cumulative chance and all eight exploration estimate fields from their input arguments. No externally computed power or chance is an input.

The first formula was wrong about negative zero. **2,017 of 50,000 new hit records failed**, even after the implementation agent had changed the tests to pass. [See what went wrong and what the full estimates cost](results/REPORT.md).

| Checkpoint | Evidence |
|---|---|
| [ca67e9d](https://github.com/Clar17y/PocketRealm-Rattle/commit/ca67e9d3237e089a8e6e263b3b1899c1adbd1fc1) | Original rule and formal specification before implementation |
| [b7faf7b](https://github.com/Clar17y/PocketRealm-Rattle/commit/b7faf7b95944bce9bcded0ae18c710a9b1d8c2e9) | First verified code and the tests that initially failed |
| [6923166](https://github.com/Clar17y/PocketRealm-Rattle/commit/692316655f7dfc6ee8910688807f89b3bd52fe61) | Test-only revision, including expectations of negative zero |
| [b6709e1](https://github.com/Clar17y/PocketRealm-Rattle/commit/b6709e189c1cd1712f3049779c4aa68bd9351227) | Original replay and disagreement record |
| [9fa2759](https://github.com/Clar17y/PocketRealm-Rattle/commit/9fa2759c586efc3027ecc4cb8c4fac2d67ea46c5) | Corrected [contract](CONTRACT.md) and [formal rule](specs/Lib.antt) |
| [4227d58](https://github.com/Clar17y/PocketRealm-Rattle/commit/4227d58e5a067ea9ac8863dd10cc9fcabb719560) | Corrected implementation and tests |

The theorem covers the numerical calls and their composition. Decoding JavaScript object shapes, obtaining random numbers and the external runtime’s exact math behavior are still validated by observation. See [Rattle's trust assumptions](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md).

## Reproduce on Linux

Use the [pinned setup](../README.md) and the [power study's platform](../power/README.md). The optional historical build needs a Git checkout containing the original commits. Timing needs rustc.

```sh
bash scripts/verify-curves.sh
python3 -B curves/reproduce_v1.py
bash scripts/benchmark-curves.sh
python3 -B curves/results/check.py ordered/curves --verify-sources
```

The first command regenerates the two earlier studies' input and answer files and the [four new comparisons](grids.sha256), checks the model, tests both implementations and runs the rejection controls. The optional second command recompiles the original verified code with the revised v1 tests and checks for the exact historical disagreement. Pass `--history PATH` for a separate Git checkout.

Run `python3 -B curves/results/check.py` for an offline check of the saved samples, core counts and selected examples. Add `--verify-sources` for the timed code at this revision.
