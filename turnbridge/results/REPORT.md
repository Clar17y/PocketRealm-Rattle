# What happens when the service actually calls Rattle?

**The calculator worked behind the original imports. The service was much slower.** Twenty synthetic service scenarios took a median of 0.449 ms with the original calculator and 29.910 ms with a persistent Rattle process. The second run gave 0.502 and 28.173 ms. These medians mix two distinct timing ranges. In a [longer run](#how-the-times-change-with-repetition) the final 16 positions had medians of 0.196 and 26.495 ms. This is a consequence of this integration design. The calculator microbenchmarks alone could not have predicted service performance.

[Scope and reproduction](../README.md) · [Build record](build.json) · [Raw comparisons](comparison.json) · [Service test evidence](vitest.json)

## Which code actually ran

The [original calculator tests](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/turns/turnCalculator.test.ts) exercised all six native operations. Each run of the unchanged [service tests](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/turnBankService.test.ts) made 51 recorded native calls in replacement mode. Both replacement directories omitted the original calculator. The test harness checked the hashes of the original files before execution and the per-suite call counts after execution.

| Operation | Calculator suite | Service suite | Separate service replay |
|---|---:|---:|---:|
| Uncapped turns | 5 | 0 | 0 |
| Fractional progress | 3 | 16 | 29 |
| Displayed turns | 6 | 16 | 29 |
| Time to cap | 5 | 11 | 16 |
| Spend | 5 | 8 | 17 |
| Validate amount | 6 | 0 | 0 |

The [differential check](../compare.mjs) also compared 72,000 native rows directly with the pinned calculator, 12,000 per operation. Another 192 calls per adapter exercised argument and reply conversion. The [service scenarios](../service.mjs) compared 26 responses, including errors, 21 attempted and 11 accepted conditional writes, read counts, entitlement checks and final rows. The two replacements agreed with TypeScript in every case.

For competing spends of seven from a balance of nine, only one spend succeeded. When the costs were seven and two, both succeeded after a conflict and a retry. A balance of 95,040 displayed as 64,800 at exact Champion expiry. Spending one then stored 64,799. A refund of one on the expired bank instead stored 64,800. With the original entitlement still active, a spend after nine seconds from 95,039 saved 90 hundredths, leaving a one-second wait. The replay also preserves the [backward-clock](../../accrual/README.md) cases. These outcomes describe the original rules.

## A failed response can follow a successful write

The [service](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/turnBankService.ts#L131-L157) calculates the next wait after the storage update. We removed a temporary link to the worker before the first call or immediately after the in-memory store accepted the write. The adapter checks the path on every call, including when the worker is already running. We restored the link and explicitly repeated the request once. The adapter never retried automatically.

| Requested change from 10 | Failure point | Stored at error | Stored after caller retry |
|---|---|---:|---:|
| Spend three | Before computation | 10 | 7 |
| Spend three | After write | 7 | 4 |
| Refund three | Before computation | 10 | 13 |
| Refund three | After write | 13 | 16 |

[All eight observations](outage.json) agree across both transports. The [probe](../outage.mjs) uses the service entry points without an enclosing transaction and immediate in-memory visibility. A surrounding transaction that rolls back on failure could behave differently. No live balance was involved. This shows why a replacement should plan the full receipt before committing and identify a retried submission even if its response was lost.

## Timings

Each cell shows the first run followed by a separate repeat. Time is milliseconds per **whole 20-scenario suite**, including setup inside the scenarios, mock storage calls and assertions. Each native suite exchanges 91 requests and replies. These figures are neither per-request latency nor a load test.

| Path | Warm ms | Fresh ms | Warm Node peak MiB | Fresh Node peak MiB |
|---|---:|---:|---:|---:|
| Original TypeScript | 0.449 / 0.502 | 119.679 / 117.025 | 82.705 / 82.795 | 81.641 / 81.211 |
| One process per call | 133.474 / 135.625 | 271.098 / 261.945 | 88.230 / 88.092 | 86.693 / 86.664 |
| Persistent process | 29.910 / 28.173 | 199.631 / 195.883 | 123.799 / 123.609 | 105.121 / 104.789 |

[First run](timing.json) · [Repeat](repeat.json) · [Driver](../benchmark.mjs) · [Schedule and receipt checks](../timing.py)

The persistent worker was 4.46× and 4.81× faster than launching 91 separate processes. The persistent path took 56–67 times as long as the original on warm runs. Both native paths do additional work for encoding, validation and transport. The persistent path uses a worker thread and blocks the calling thread on a shared signal. A busy server could delay unrelated requests while it waits. No experiment here isolates the compiler’s contribution to the gap.

Each run balanced the three modes over all six launch orders. For warm measurements, six processes per mode each ran five warmups followed by two timed suites. The inner clock excludes receipt hashing and native call-count validation. For fresh measurements, after five warmups per mode the parent timed twelve separate launches through exit, including loading the pinned game files via Git, runtime and worker startup, checks, output and shutdown. The baseline and replacement load different module graphs. Each suite had to reproduce the same receipt digest. Memory is the median of each Node process’s own Linux VmHWM, sampled before exit. It includes the worker thread in persistent mode and excludes the native child, Git subprocesses and parent driver. It cannot establish total application memory.

### How the times change with repetition

Five warmups did not give a stable result. In all twelve persistent processes the second timed suite was faster. In the first run, positions one and two ranged from 33.656 to 36.872 ms and 23.631 to 26.164 ms respectively. In the repeat they ranged from 30.495 to 38.123 ms and 24.114 to 25.851 ms. The pooled persistent median in each run sits between the two groups. The ratios above describe only that short schedule.

We kept the driver, inputs, five warmups, CPU pair, native worker and all six launch orders and extended each process to 64 timed suites. Each row below pools positions across the six processes of that mode. The [new measurements](positions.json) show that the original calculator also got faster. The separation survives longer runs. These observations do not identify its cause or establish a steady state.

| Timed position | Original ms | Per call ms | Persistent ms |
|---|---:|---:|---:|
| 1 | 0.479 | 137.473 | 37.373 |
| 2 | 0.505 | 133.184 | 24.943 |
| 3–8 | 0.551 | 132.517 | 26.724 |
| 9–16 | 0.312 | 132.647 | 26.668 |
| 17–32 | 0.307 | 134.561 | 25.928 |
| 33–48 | 0.191 | 133.568 | 26.543 |
| 49–64 | 0.196 | 133.197 | 26.495 |

## What the compiler checked

The [formal model](../specs/Lib.antt) uses signed magnitudes, hundredths of a turn and integer time. The [kernel](../src/lib.rt) proves the six operation results within the [declared bounds](../CONTRACT.md), including the earliest whole-second wait. It calls the existing spend and accrual rules. Three accrual helpers became public without changing their bodies. The [accrual rerun](followup.json) reproduced the [original binary hash](../../accrual/results/build.json) and all 11 fault refusals and 44 diagnostic challenges. The worker validates its inputs before calling the library. The proof does not establish that every input frame is decoded or every output serialized correctly. It does not prove equivalence to arbitrary JavaScript, the service, transactions or process lifecycle. The [compiler trust assumptions](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md) apply.

- Six native test groups passed. A second ceiling calculation inverted the saturation branch and used one plus the quotient of the remaining credit minus one. It passed the unchanged tests and proofs.
- The [15 deliberate changes](../controls.py) all failed at the expected obligations twice. Twelve had solver witnesses. Removing an offset clamp, adding one too much before ceiling division and swapping amount bounds produced unproved goals without a witness. All 60 damaged diagnostic checks and 15 inverted witness expectations were refused per run.
- The [124 wire checks](../wire.py) exercised valid, malformed and interrupted requests. The 22 Node tests covered [operation validation](../transport.test.mjs) and [channel lifetime](../channel.test.mjs), including truncation, duplicate replies, timeout, stale messages, a complete final reply before exit and cleanup.

## Engineering record

The [four build records](build.json) retain the first library run, the first worker, an unsuccessful attempt to bound the input buffer and the repair. The initial library took 22.23 seconds and the first tests 27.20 seconds. The first O3 link took 20.75 seconds. The new 188-byte buffer initially left a slice-bound obligation open. An explicit final length guard closed it without changing the specification. The final cached library and test commands took 9.10 and 8.30 seconds. The checked link took 19.98 seconds with 1,232,260 KiB peak resident memory. Its executable matched the verdict bytes with no axioms sidecar. The integrated verification script took 233.38 seconds including negative builds and replays.

The first kernel and adapter assignments took about 555 and 505 seconds. The persistent channel took two assignments of 625 and 508 seconds. The second removed a race where shutdown could erase a complete response before the caller woke. The timing reader initially accepted a short run if its smoke flag was changed. It now checks the exact plan. These are elapsed task times including waits. They can overlap, exclude orchestration and review, and cannot establish an AI productivity advantage. No human code repair was needed. The cost and maintenance burden of the transport are reasons to test a complete native action next.
