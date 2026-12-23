# Faster checks for deliberate faults

The [world boss study](../bossround/README.md) changes the implementation 21 ways and requires the verifier to reject each change for a specific reason. **One three-job build cut the median time for this step from 368 to 133 seconds.** The same 21 rejections and 84 challenges to the saved diagnostics passed in every run. This shortens the research cycle. It has no effect on how fast a player can take a turn.

[Recorded runs](timings.json) · [Trial](trial.py) · [Evidence reader](check.py) · [Bazel event reader](../measure/batch.py) · [Failure tests](../measure/test_mutations.py)

## What the clock measured

Each entry is elapsed seconds for one complete set of 21 changes. The ratio divides the serial median by the row median.

| Mode | First run | Second run | Median | Speedup |
|---|---:|---:|---:|---:|
| serial | 371.053 | 363.992 | 367.522 | 1.00× |
| one | 318.099 | 322.587 | 320.343 | 1.15× |
| three | 134.337 | 132.579 | 133.458 | 2.75× |

The serial mode starts Bazel for each fault. The other modes start it once with `--keep_going` and either one or three jobs. One job saved about 13% relative to separate starts. Three jobs saved a further 58% relative to one. Bazel jobs limit simultaneous actions. They do not limit every compiler thread.

We ran serial, one, three, three, one, serial in the same prepared Linux workspace, with the same compiler, Bazel 9.3.1 and a warm local action cache. The serial invocations had a three-job limit each. A new temporary package path was used on every trial. A local lock excluded other scheduled builds and benchmarks during each measurement. Other work could run between trials. The [timer](trial.py) includes staging the changed sources, building, reading and checking diagnostics, writing the individual logs and removing the temporary packages. It excludes the lock wait, source hashing, original proof, positive alternatives, game replays and benchmarks. Those other checks still run in the full scripts.

Two observations per mode on one machine are enough to report these runs. They give little information about variance, cold caches or other hardware. The source hashes identify the local driver, diagnostic readers and changed package inputs. They do not cover all transitive dependencies. The [root setup](../README.md#reproduce-from-source) pins the compiler and source revisions.

### Why we repeated the comparison

In the [initial six trials](initial.json) only the local launcher supplied the serial job limit. The first measurement at [79df59d](https://github.com/Clar17y/PocketRealm-Rattle/tree/79df59d24dc5771dc6af9e26ee61f11466fd461e) gave 360.463, 309.862 and 131.900 seconds. The code now passes the job limit directly even for separate builds. We also corrected reporting for unreadable UTF-8 diagnostics. The run still fails, and the error now identifies the preserved diagnostics. The table above uses a complete repeat with both changes. The first study’s input hashes remain attached to its own data.

## Deciding which failures count

A failed multi-target build alone says very little. The [reader](../measure/batch.py) requires Bazel to report a failed build and each requested target to identify a failed Rattle theorem action. It checks the package, output name, configuration when available, action status, source location and complete diagnostic. A failure from a test companion cannot stand in for a missing library rejection. Companion failures must also agree. Missing, duplicate, aborted, foreign or unattributed failures stop the run.

The existing [classifier](../measure/mutations.py) still checks the exact function, obligations and expected solver evidence. The [diagnostic challenges](../measure/diagnostics.py) remove the theorem marker, change a goal, add an error or add a goal. A missed proof without a solver witness is recorded separately from a demonstrated counterexample. A passing mutation, a syntax error or an unrelated build failure does not count as a rejected game rule.

All logs from the current batch must pass before replacing earlier individual logs. Replacement is atomic per file. A filesystem error between replacements can leave a mixture of runs, so use the command’s final success as the acceptance signal. Failure diagnostics stay under the ignored `ordered/<study>/.failed/` directory when available. Use trusted local Bazel output and one writer per checkout. The reader is designed for local Linux file references and inline event data.

We ran the complete [monster rotation](../rotation/controls.py), [duel](../battle/controls.py) and [world boss](../bossround/controls.py) scripts in separate workspaces. They refused 19, 23 and 21 changes respectively and rejected 76, 92 and 84 corrupted diagnostics. The duel’s separate commuted addition still fails without a proof helper. Its equivalent checked implementation still passes. We also exercised an equivalent passing program and a syntax error against the batch reader. Neither counted as the expected proof failure.

## Reproduce

From the repository root with Python 3.11 or later, validate the table and run the focused tests. Use [the measured commit](https://github.com/Clar17y/PocketRealm-Rattle/tree/59f6cb455e0f737008551a44b938697452a924ba) for the original `--verify-sources` check. The native game later added support for package paths that differ from their Bazel target names. Omit `--verify-sources` to read the historical table from a newer checkout.

```sh
python3 -B proofbatch/check.py --verify-sources
python3 -B -m unittest discover -s measure -p test_mutations.py
python3 -B -m unittest discover -s proofbatch
```

On Linux with the [source setup](../README.md#reproduce-from-source), the following scripts each use the new default. Set `RATTLE_CONTROL_JOBS=1` or `2` to reduce concurrency, or `RATTLE_CONTROL_SERIAL=1` for the original per-fault path. A batch error never switches modes automatically.

```sh
bash scripts/verify-rotation.sh
bash scripts/verify-battle.sh
bash scripts/verify-bossround.sh
```

For a new six-run comparison, first build the unmodified world boss target. Use the same Bazel configuration and cache throughout. The recorded run used the same local disk cache throughout. The trial driver supplies all three job limits directly. The commands below use the local Bazel cache. Keep other work off the machine during measurements.

```sh
set -eu
bazel --batch --ignore_all_rc_files build //bossround:bossround
runs=$(mktemp -d)
i=0
for mode in serial one three three one serial; do
  i=$((i+1))
  python3 -B proofbatch/trial.py "$mode" > "$runs/$i.json"
done
python3 -B proofbatch/check.py --verify-sources "$runs"/[1-6].json
```
