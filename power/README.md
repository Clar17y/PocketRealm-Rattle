# Matching the pinned Linux power function

The [original hit](../accuracy/results/REPORT.md) and [exploration](../exploration/results/REPORT.md) experiments found real disagreements between Rattle’s built-in power and Node. We kept those programs unchanged and tried a separate, fully native calculation. Both checked implementations matched all **885,248** tested powers, including the previously differing cases. That compatibility has a [measured cost](results/REPORT.md).

The [contract](CONTRACT.md) and [formal graph](specs/Lib.antt) were frozen at `727af9a` before the [kernel](src/lib.rt) at `26338a4`. The public theorem covers the complete calculation on two binary64 encodings. [Explicit proofs](proofs/Lib.antt) connect the static arrays to the stipulated data and combine the stages. Compatibility with a particular external math library remains a test result. These tests target Node 24.24.0 on the specified x86-64 Linux runtime. Other engines, library versions and architectures may give different answers.

The scalar algorithm and its 640 table words are adapted from [Arm Optimized Routines v23.01](https://github.com/ARM-software/optimized-routines/tree/v23.01/math) under the [MIT option](CONTRACT.md#source-and-license). The code uses no host math call or foreign function interface. See also Rattle’s [trust assumptions](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md).

## Reproduce on Linux

Follow the [root instructions](../README.md) for the game and compiler pins, Bazel, Node and Python. Timing also requires rustc. This run used glibc 2.39. Reproduction compares exact results and may flag a different runtime.

```sh
bash scripts/verify-power.sh
bash scripts/benchmark-power.sh
python3 -B power/results/check.py ordered/power --verify-sources
```

The verification script regenerates the earlier fixtures, checks their [accuracy](../accuracy/grids.sha256) and [exploration](../exploration/grids.sha256) hashes and removes the recorded powers from the native inputs. It adds [supplemental cases](reference.mjs) and compares [both Node paths](runtime.mjs) as well as the host [math library](model.py). It tests the corrected arithmetic and a second implementation under the same specification, verifies the optimized binaries, compares full outputs and rejects targeted edits. The timed worker has the same narrower decision output as the original accuracy study.

To repeat the optional C comparison with GCC 13.3, run `python3 -B power/arm_probe.py PATH_TO_ARM_MATH` after verification. Supply the `math` directory from [v23.01](https://github.com/ARM-software/optimized-routines/tree/v23.01/math). The script checks the five source hashes, verifies 640 frozen table words and 17 scalar constants, and compiles only in a temporary folder.

Run `python3 -B power/results/check.py` to audit the saved timing tables and selected counts without compiling. Use `--verify-sources` on the [measured revision](https://github.com/Clar17y/PocketRealm-Rattle/tree/4272963dce07560c49527af584dd228df83ff5a9) for source hashes. The later [composition](../curves/README.md) makes the same bit conversion public for reuse. The [historical audit](../evidence/SOURCES.md) checks the original source bytes from a later checkout. This offline reader cannot substitute for re-running the proof or the byte comparisons.
