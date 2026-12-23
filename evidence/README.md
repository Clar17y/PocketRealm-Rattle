# Should PocketRealm use a verified native engine?

**Keep the checked kernels for deterministic game rules and test a persistent worker on whole battles before moving a request path.** The evidence through [PR #30](https://github.com/Clar17y/PocketRealm-Rattle/pull/30) favors native execution for the measured calculations. Rust usually had the shorter warm compute time. Rattle’s strongest result is a different one. The verifier rejected specific changes that ordinary tests had missed, and it accepted alternative code when the rule stayed intact.

This snapshot covers 28 workloads, each in two input orders. The [measurements](comparison.md) and [experiment index](../README.md) link to the individual studies.

| Question | Result across 56 comparisons |
|---|---|
| Which computed the batch faster after warm-up? | Rattle had a lower median than numeric Node in 56. Rust had a lower median than Rattle in 39. |
| How sensitive was the native ranking? | In 12 comparisons the larger median was within 5% of the smaller one. The native leader differed between input orders in five primary series. |
| Which finished first from a fresh process? | Rattle had lower total time than Rust in 42. This includes parsing, output and shutdown. |
| Which used less peak memory? | Rattle had lower median worker peak than Rust in 50. Each implementation chose how to represent and retain the batch. |

![Original and shuffled Rust to Rattle warm-time ratios by workload. The primary series have different leaders across orders in five studies.](native.svg)

The chart uses a logarithmic scale and sorts by the geometric mean of the two ratios within each workload. A dot to the left of one means Rust took less time. See the [numerical table](comparison.md) for every value.

## Where the research changed our view

**A proof catches mistakes in an implementation.** The [regeneration study](../regen/results/REPORT.md) tried rounding the wait down. The change survived the game’s calculator tests but failed the checked requirement. A behavior-preserving alternative passed. This is a useful way to constrain edits when the required property is explicit.

**The requirement can still be wrong.** Our [first boss program](../boss/results/REPORT.md) passed verification and nine native test groups, then failed 183 of 24,000 rounds. The specification incorrectly waived stamina for a health potion. A corrected rule matched the unchanged cases. Preserving both versions makes this failure independently reproducible. It also shows why someone defining intent still needs an independent reference or other evidence.

**A runtime choice can change an outcome.** The [original hit calculation](../accuracy/results/REPORT.md) gave different probabilities on 24 score pairs even though ordinary mixed decisions agreed. The [replacement power graph](../power/results/REPORT.md) matched 885,248 tested powers on the pinned Linux runtime. It cost 54–57% more warm time in the hit benchmark than built-in Rattle across two series. Substituting this path for the original would change the ordered hit comparison from a Rattle win to a Rust win. Rust was already faster on the shuffled inputs.

**The right unit of work matters.** On [inventory](../inventory/results/REPORT.md), local numeric JavaScript took about 29–31 nanoseconds per plan in a separate transport probe. Sending one request at a time across a long-lived text pipe took about 23–24 microseconds per plan. Batching 4,096 requests still cost about 1.3 microseconds per plan. A native kernel can finish long before its caller has paid for serialization. The [duel study](../duel/results/REPORT.md) is a better candidate for testing the boundary because a whole battle includes initiative, up to 100 rounds, damage, effects and final resource accounting.

## How to interpret the comparison

The [series file](series.json) pins one main run per workload. The primary comparison uses numeric Node and native code with matching projected outputs. Some original game paths also construct objects, resolve strings, copy state or build logs. Their timings are in the individual reports. Combining them with the numeric controls would overstate what can be attributed to language choice.

* The first [spending experiment](../README.md#what-the-proof-caught) predates the two additional controls. Its reader still runs. The power experiment reuses the hit inputs and is checked separately to avoid counting the same workload twice.
* Inventory uses early exit in all three controls. The original Rattle full scan would lose to Rust on both orders. For [XP](../progression/results/REPORT.md) the primary panel uses linear search in all three languages. The separate binary search improved Rattle and slowed Rust. [Sale pricing](../sales/results/REPORT.md) uses the prices panel, and [regeneration](../regen/results/REPORT.md) uses the first published series and the original implementation.
* The original hit benchmark measures decisions on mixed rolls. It omits the probability bits. The exploration benchmark measures simulation steps. It excludes the power-based preview. Timed agreement has only the meaning of the specific outputs compared.
* The original order always ran before the shuffled order. Time and machine conditions may contribute to the differences. In [group healing](../support/results/REPORT.md) the two orders had different native leaders in the first series, but Rattle led both by a small margin in the repeat.
* Each relative comparison uses a ratio of medians, with one vote per workload and order in the counts. A strict lower time wins even for a small difference. The process-group comparison checks whether the same worker had the lower median in **every** group. The 5% band is descriptive. A shared CPU, repeated inputs and correlated passes limit generalization. Neither rows nor workloads are a random sample of production traffic.

## What is known about effort

The [engineering summary](comparison.md#recorded-engineering-time) reports separate command medians for the eleven studies recording all three fields as `library_s`, `tests_s` and `link_s`. It also covers initial worker time in 25 studies. The records vary in scope and cache state. Test and theorem actions can overlap. A worker duration can include waits, and a successful generation task can still require the host to run the compiler.

The [damage](../damage/results/REPORT.md) and [boss](../boss/results/REPORT.md) studies record repairs after an apparently successful implementation. This project has no randomized comparison of developers or models, complete intervention log, production cost series or controlled sample of long-term maintenance tasks. We cannot estimate labor savings or identify how much of any speed difference comes from formal verification itself.

The [migration ledger](../migration/README.md) records which public engine names have bounded, partial or observational evidence. A complete list of names leaves API integration, data access, live scheduling, full log equivalence and many composed behaviors open. The public repository is an isolated research project. No live game change follows from these results.

## Reproduce

From the repository root with Python 3.11 or later, run the commands below. The first command also requires the full local Git history. It runs the saved result readers and checks 692 measured source references from 38 measurement files, plus 27 other records, against the cited commits. These counts include repeat references to shared files. The comparison and chart must match the committed versions byte for byte.

```sh
python3 -B evidence/check.py --verify-history
python3 -B -m unittest discover -s evidence
```

Use `python3 -B evidence/check.py` for the offline reader and rendering checks alone. The optional `--write` flag regenerates just the table and chart. The [source audit](SOURCES.md) distinguishes the code originally measured from later edits. In this snapshot the combat loader had changed since the action, damage and accuracy runs. All three earlier source hashes verified at their respective commits. The audit does not recompile programs or rerun benchmarks.
