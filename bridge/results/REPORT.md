# How much of a battle speedup survives the process boundary?

**A single binary request beat the original game projection, but local numeric Node beat every worker configuration in both runs.** Returning a full Rattle trace took 33.290 microseconds per fight in the first ordered trial, compared with 74.627 for the original game and 3.233 for the in-process numeric version. In batches of 64, the Rattle cost fell to 5.095. The separate process is a way to call a checked kernel. On this workload it adds expense compared with keeping the same numeric work in Node.

The earlier [inventory experiment](../../inventory/results/REPORT.md#crossing-the-process-boundary) found that sending one small plan through a text pipe cost far more than local computation. This experiment changes both the workload and the protocol. A direct comparison between the two studies cannot isolate the effect of binary encoding.

## Warm caller and worker

Median microseconds per fight, including request encoding and validation, pipe communication, full battle computation, reply encoding, and client decoding and structural checks for the two native workers. Each observation times all 2,048 battles, then divides by 2,048. The cells are amortized costs. They are not percentiles of individual player requests.

| Worker | Result | Fights per request | Ordered | Shuffled | Repeat ordered | Repeat shuffled |
|---|---|---:|---:|---:|---:|---:|
| Game on Node | Trace | local | 74.627 | 75.093 | 72.057 | 73.105 |
| Numeric Node | Trace | local | 3.233 | 3.375 | 3.086 | 2.977 |
| Rattle | Summary | 1 | 31.253 | 31.168 | 30.329 | 31.180 |
| Rust | Summary | 1 | 30.732 | 30.373 | 30.473 | 31.718 |
| Rattle | Trace | 1 | 33.290 | 32.919 | 32.338 | 33.764 |
| Rust | Trace | 1 | 32.541 | 32.741 | 32.117 | 33.084 |
| Rattle | Summary | 8 | 7.467 | 7.290 | 7.196 | 7.271 |
| Rust | Summary | 8 | 6.860 | 6.830 | 6.831 | 6.987 |
| Rattle | Trace | 8 | 8.537 | 8.447 | 8.474 | 8.452 |
| Rust | Trace | 8 | 8.590 | 8.530 | 8.301 | 8.585 |
| Rattle | Summary | 64 | 3.727 | 3.877 | 3.723 | 3.849 |
| Rust | Summary | 64 | 3.482 | 3.515 | 3.370 | 3.458 |
| Rattle | Trace | 64 | 5.095 | 4.980 | 4.910 | 4.953 |
| Rust | Trace | 64 | 5.316 | 5.302 | 4.957 | 4.996 |

**The cost of the result matters more in large batches.** At one fight per request, changing from the full trace to a ten-word summary saved about two microseconds on the first ordered Rattle run. At 64 fights, the summary brought time down from 5.095 to 3.727 microseconds per fight. Both workers still ran all 79,895 rounds. They reduced the output only after computing each full trace. Neither implementation skipped attacks, missed turns or periodic effects.

Per pass the inputs contain 3,366,912 payload bytes. Across all 2,048 battles the traces carry 1,126,722 data words, or 4,506,888 bytes. Summaries carry 20,480 words, or 81,920 bytes. These figures exclude batch headers and per-record lengths. A real caller that needs the detailed log cannot simply choose the smaller reply.

The full game path constructs original log records, including strings and effects, before selecting the requested numbers. Numeric Node and both native implementations fill numerical records directly. Keeping a compact representation changes the work substantially. On individual trace requests Rattle and Rust were within a microsecond of each other in both orders and both series. We cannot attribute the game-to-numeric timing gap to verification, syntax or compilation alone.

## First reply and memory

For each new child we sent the same ten-round battle, original row 74, and waited for the decoded trace. The Node caller was already running. The timer starts before process creation and stops after the first reply, excluding shutdown. The paired fresh sequence alternated worker order, discarded two pairs and retained twelve. Peak memory is a separate observation from the warm batches.

| Worker | First reply ms | Repeat first reply ms | Warm worker peak range KiB |
|---|---:|---:|---:|
| Rattle | 4.361 | 4.574 | 644–756 |
| Rust | 4.762 | 4.914 | 2324–2440 |

The range covers Linux `VmHWM` read from each live worker at the end of its block, eight processes per implementation across two runs. These are small, isolated workers. The readings exclude Node, kernel pipe buffers and the rest of the application. The startup cost favors retaining a process across requests.

## What the protocol checks

The [wire contract](../CONTRACT.md) specifies little-endian word order, bounded sizes, sequence numbers and two reply forms. A summary has the outcome, completed rounds, number of draws used, total damage by A and the six actual terminal balances. It therefore captures [a charge that can be absent from the last log](../../duel/results/REPORT.md). A trace adds per-round actions, execution flags, damage and healing in place of just the final balances.

* The [checked library](../src/lib.rt) verifies the exact header predicate, length limits, legal fighter and tape values, word encoding and reconstruction, and the full or summary source index. The highest valid summary index maps to the last word of the final round. The alternative uses a different arithmetic grouping, reverses the draw boundary branch and changes the order of the index cases. Both passed five native test groups and the O3 verdict checks with fallback disabled.
* The [independent protocol test](../protocol.py) sent both modes for all 3,968 fights across 180 frames in one stream per worker. It also tested fragmented writes and the 719,380-byte maximum reply. All 23 malformed cases stopped the process with a failure after the previous successful response, without a partial response to the bad frame. [Wire digests](protocol.json).
* The [Node integration test](../integration.mjs) compared 31,744 fight projections per worker, including the effects corpus, both modes and batch sizes 1, 8, 64 and 128. It also exercised an invalid call, a pre-cancelled call, busy rejection, in-flight cancellation, repeated close and recovery with a fresh child. [Results](integration.json).
* The [client tests](../client.test.mjs) exercise 51 cases including fragmented and malformed replies, missing executables, simulated broken pipes, pending writes, timeout and close races. The client holds one active request. Once a sent request fails it retires the process instead of sending another request into an uncertain stream.
* All [fifteen deliberate faults](../controls.py) reached their intended failed obligations on two runs. The diagnostic classifier rejected 60 altered logs per run. The compiler supplied a concrete input for a duplicated byte. Encoding 256 with the second byte copied into the third produced bytes 0, 1, 1, 0. Decoding those gives 65,792, so the round-trip property failed. These proofs leave the actual stream loops, per-battle calls, operating system and Node lifecycle to testing.

## Measurement design

The [driver](../benchmark.mjs) used Node 24.24.0 and both children on logical CPU 15 on Ubuntu 24.04 under WSL 2, Ryzen 7 5700X3D. The four blocks used original, shuffled, shuffled and original order. Both shuffled blocks use the same permutation of complete inputs and answers with seed 20261231. A new pair of child processes starts each block. Each of fourteen configurations had four discarded and fourteen retained passes per block. A balanced rotation gives every configuration each position and each directed neighbor once among the retained passes.

Each local path starts with prepared inputs and writes a full numerical trace. The game uses the [actual pinned resolver](../../duel/game.mjs) and prebuilt fighters. The numeric path uses the [original numeric benchmark](../../duel/bench.mjs). The native paths take the same prepared numerical tape. The caller awaits asynchronous exchanges sequentially, with one outstanding batch. Results are compared field by field to the game answers after **every** timed or discarded pass. A single caller and a single CPU deliberately exclude concurrent client queues and multicore scaling. The input tapes already exist. The cost of obtaining those draws and of translating arbitrary application objects remains outside the measurement.

The [first series](timing.json) and [repeat](repeat.json) use identical input, source and executable hashes. The [reader](check.py) validates both rotations, frame counts, fresh pairs and table cells. The [build record](build.json) includes the compiled workers and their sources. A new output tree with cached dependencies took 20.77 seconds to build the checked framing library and 19.96 seconds for its test command. Staging and checking the optimized Rattle worker took 17.34 seconds in the first recorded build. Rust compilation took 0.62 seconds. The two tools check different properties.

The initial kernel, service adapter, Rust worker and Node client generation tasks took approximately 405, 327, 76 and 446 seconds, respectively. These include tool and lock waits, can overlap and exclude orchestration, integration, reporting and review. No human code repair was needed. A redundant per-result length check was removed before measurement. A separate build during wrapper verification reproduced the same native binaries.

## Deployment implication

Keep this interface experimental. It carries two fixed slots and a prebuilt tape. It has no inventory, full messages, general templates or persisted consequences. Real call sites such as [training](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/trainingService.ts#L119) and [ambush resolution](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/explorationOutcome/ambush.ts#L231) require more than this projection. Batching also assumes multiple complete requests are available together. No latency benefit is established for a live endpoint. [Reproduction and client example](../README.md).
