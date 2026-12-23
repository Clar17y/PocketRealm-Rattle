# What changed when the rules became larger?

**Rattle and numeric Node split the warm comparisons evenly. Rust had the lowest warm time in 26 of 28 comparisons.** The strongest reason to keep experimenting with Rattle is the ability to check a whole transition after changing how it is implemented. These results give no general performance reason to replace the running game with Rattle.

[Results and study links](RESULTS.md) · [Original 28 workloads](../evidence/README.md) · [Migration ledger](../migration/README.md) · [Index for PRs #1–42](../reports/README.md)

## What has actually moved

By [PR #48](https://github.com/Clar17y/PocketRealm-Rattle/pull/48), the research repository contained checked numerical rules corresponding to all **138 runtime names** exported by the pinned game engine. That includes 134 functions, three re-exports and one constant. The units vary from a single predicate to a complete bounded battle. They cannot be used to estimate the percentage of the application migrated.

The Rattle programs compile and run. The [duel loop](../battle/results/REPORT.md) reproduced 27,968 fights, including the effects and resource balances in every recorded round. The [world boss](../bossround/results/REPORT.md) programs reproduced 209,739 group rounds. The [raid](../raidround/results/REPORT.md) programs matched 80,192 rounds with up to eight combatants per side. The three studies fix a 0.5 hit chance and restrict the available actions. Their proofs cover mathematical descriptions of these projections. Evidence that those descriptions match the game comes from independent comparisons.

The published game, client, services and database remain unchanged. The research includes [local calls from Node](../bridge/results/REPORT.md) and [simulated service writes](../bank/results/REPORT.md). It does not demonstrate safe replacement of live authentication, storage, transaction isolation or request processing.

## Speed depends on the work

The [first comparison](../evidence/README.md) measured 28 numerical workloads in two orders. Rattle had lower warm medians than numeric Node in all 56 comparisons. The present snapshot adds 16 studies from PRs #32–48, excluding the index itself. Fourteen include the three workers needed for a direct numerical comparison. We keep these collections separate. Several later studies revisit earlier rules with larger outputs, so adding the counts would give some rules more votes.

![Ratios for fourteen later workloads. Rattle led numeric Node on seven and Rust on one, in both input orders.](warm.svg)

Each point compares median time to complete the same batch. Within the later group the warm winner stayed the same across both input orders and across all eight process groups for each comparison with Rattle. Numeric Node led on both spell studies, the complete duel, room and role assignment, spawn selection and raw wheel validation. Rattle led on the seven others. Only [hit decisions and previews](../curves/results/REPORT.md) had a lower Rattle median than Rust.

The comparison changes when measuring a fresh process. Rattle finished sooner than numeric Node in all 28 comparisons and sooner than Rust in 15. It had lower median peak resident memory than Node in 28 and Rust in 22. Fresh totals include runtime startup, parsing, allocation, output and exit. Ten of the fourteen numeric Node workers also load the original game modules at startup. The exceptions are expedition rooms, monster rotations, the duel loop and group raid rounds. That extra work is included in the elapsed times and may affect the memory peaks. Reusing an existing Node process avoids much of the startup cost. The [full table](RESULTS.md#fresh-processes) identifies the units and inputs.

### Why the controls matter

- **Changing the algorithm can matter more than the implementation language.** One [monster record](../rotation/results/REPORT.md) contained 128 colliding names with long common prefixes. Shortening those names while preserving the entire numerical output cut Rattle’s median batch time by 61%. Its search repeatedly normalized bytes that the other workers normalized once.
- **The work can move across a benchmark boundary.** The [encounter assignment comparison](../assignment/results/REPORT.md) measures the same individual draws for all three workers in the expanded panel. Using only a partly precomputed mask would exaggerate some differences. We use the expanded panel in the chart.
- **A process boundary can erase an advantage.** A [single local duel call](../bridge/results/REPORT.md) took 33.290 microseconds through a persistent binary Rattle worker in one ordered trial. In-process numeric Node took 3.233. Even batching 64 brought Rattle only to 5.095 per fight. That experiment used the earlier duel implementation. It has no vote in the computation chart.

## What the verifier adds

Earlier experiments caught a [wait error that passed all 28 calculator tests](../regen/results/REPORT.md) and preserved a [mistaken potion requirement](../boss/results/REPORT.md) that passed verification yet disagreed with 183 game rounds. The newer work strengthens the evidence in two directions.

First, a postcondition can cover a sequence of calls. The [complete party rule](../bossround/specs/Lib.antt) fixes who receives a roll after another participant defends and how healing affects the next attack. The [raid rule](../raidround/specs/Lib.antt) recomputes the target after a death and tracks a shared random stream. In the game comparison, changing how rolls were paired made 1,670 apparent losses disappear without changing aggregate survival. Choosing what to hold fixed is part of experiment design.

Second, a failed proof still needs diagnosis. Reversing two unsigned addends in a [recursive battle loop](../battle/results/REPORT.md) defeated the automatic tactic. A small checked helper expressed the same sum as a postcondition, allowing the reversed expression to verify. A type error, timeout or unproved goal alone cannot establish a game bug.

## Engineering cost and deployment

In six studies, the [earlier worker and complete transition](RESULTS.md#earlier-verified-steps-and-complete-transitions) ran side by side. The complete version took longer in all twelve warm median comparisons, by 4.4% to 401.4%. The programs use different algorithms, layouts and intermediate records. In the largest gap one worker reconstructs role arrays from inputs the earlier one can already use as masks. These comparisons do not isolate a runtime cost of verification.

Across the fifteen later computation studies, median recorded times were 17.75 seconds for the library command, 22.02 seconds for native tests and 17.73 seconds for the checked O3 link. Those commands reused cached dependencies. Rejections and repairs add work. The [individual build records](RESULTS.md#engineering-record) distinguish elapsed worker time, failed attempts and successful commands. The project has no matched human implementation team, comparable token accounting or longitudinal maintenance history. It cannot establish an AI productivity advantage or a new division of labor between humans and agents.

**Recommendation.** Keep the live TypeScript interfaces stable. Test an individual service with the original calculator replaced, require identical receipts, errors and conditional writes, and measure the entire call. For performance-sensitive work compare with numeric Node and Rust before choosing a runtime. For assurance-sensitive work specify the actual state transition and keep an independent game replay even when the proof passes.

## Reproduce and inspect the evidence

The [study manifest](series.json) selects one primary run per study and lists related data. We use the main timing run unless numeric Node is in a separate panel, with the expanded role comparison described above. The exploration sequence study compares two Rattle workers, Rust and the original game path. It contributes to the step comparison and has no direct numeric Node result. The transport study is separate. Medians come from raw samples. One comparison is one study in one input order. No totals weight by batch size, and no confidence interval assumes that repeated passes within a process are independent.

From the repository root with Python 3.11 or later, run the following commands. The first needs full local Git history. It never downloads missing objects. Omit `--verify-history` to run the individual readers and check the generated tables and figure without Git history.

```sh
python3 -B synthesis/check.py --verify-history
python3 -B -m unittest discover -s synthesis
python3 -B -m unittest discover -s evidence
```

The earlier history audit checks 692 source references in 38 measurements plus 27 other files. The new one checks 834 references in 32 measurements plus 48 other records. References can repeat across experiments. The history check compares saved result bytes and source hashes with the corresponding merge. It distinguishes changes to current working files from missing or changed historical evidence. Derived build products are covered by individual readers where specified. This command does not rebuild the compiler or rerun native proofs.

Run `python3 -B synthesis/check.py --write` to regenerate the table and figure. Follow each study’s scope link for the native build and replay instructions.
