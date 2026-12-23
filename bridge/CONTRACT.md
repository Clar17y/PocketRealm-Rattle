# A binary boundary for complete duels, v1

Keep the [duel rules](../duel/CONTRACT.md), [input tapes](../duel/grids.sha256) and numerical battle loop unchanged. Test an isolated Node caller with a single long-lived local child process. Compare returning a complete trace and returning only the terminal summary. The caller already has numerical inputs. It must not transmit precomputed answers, initiative, chosen actions or the number of rounds to execute.

## Request and reply

Use little-endian unsigned integers. Each request begins with four 32-bit words. They are the magic value `0x314c5544` (bytes DUL1), a nonzero caller sequence number, a count from 1 to 128, and a mode (0 summary or 1 trace). Each fight has exactly 822 unsigned 16-bit values. The first ten describe A, the next ten describe B, and the last 802 are the original draw codes. Field order and ranges are those of the duel contract. HP starts at 1–100, resources at 0–100, speed at 0–30, both defences at 0–100, damage at 1 ≤ low ≤ high ≤ 60 and both slot codes at 0–14. Draw codes are 0–999. A complete request has 16 + 1,644 × count bytes.

Each reply has five 32-bit words in its header. They are `0x31534e41` (bytes ANS1), the request sequence, count, mode, and body length in bytes excluding this header. Preserve request order. Every result begins with a 32-bit count of the following words, then those unsigned 32-bit words.

* A trace has four fields followed by fourteen for each completed round, exactly as in the [duel projection](../duel/game.mjs). A battle has 1–100 rounds. The header fields are outcome (1 A wins, 2 B wins, 3 draw), rounds, draws used and total damage dealt by A. Each round contains A and B action codes, executed flags, damage dealt, actual healing, final HP, stamina and mana in that pairwise order.
* A summary has ten fields. Return the same four header fields, then the last round’s six closing balances in the same order. The last actor still pays even after a lethal hit. Always calculate the full battle, including effects and all draws. Only the wire output is shortened.
* Every valid response body is a multiple of four bytes. A summary body has 44 × count bytes. A trace body has at least 76 × count and at most 5,620 × count bytes. Across all legal requests at most 719,360 body bytes are needed.

## Behavior at the boundary

The worker reads sequential frames until clean EOF between frames. It must handle fragmentation and multiple frames in a single write. A truncated header, truncated body, invalid header or invalid input terminates the worker unsuccessfully. Emit no bytes for that request, even if an earlier battle in it was valid. Previously completed replies are preserved. The same rule applies to both native workers. No unbounded allocation from a header.

A Node client accepts one in-flight request. A busy call fails without disturbing the active one. A missing reply, mismatched sequence, mode, count, impossible length, malformed result, worker exit or stream failure rejects the active request and retires the client. A timeout or cancellation while in flight also retires it. An already cancelled signal or invalid caller input is rejected before writing and leaves the idle client usable. No retry, no recycling a failed stream and no late response delivered to the next caller. Closing is idempotent, reaps the child and rejects any outstanding request, including during backpressure. A fresh client can use a new process.

## What to prove and measure

The [formal rules](specs/Lib.antt) cover byte arithmetic and round trips, request-header acceptance, bounded payloads, the allowed numerical fields and the exact indices selected from a full result. Worker control flow, parsing, the battle loop, Node object conversion and process lifetime are exercised by tests. They are outside the new arithmetic proof.

Run the original game and the two native workers on the same 2,048 complete battles and the extra 1,920 effect cases. Use the same prerecorded tapes. Compare every output, including row order, after each timed pass. Separate startup from warm measurements. Include packing, IPC, calculation, validation and decoding in the timed boundary. Test one request at a time as well as larger batches. Keep worker startup, timeout and unexpected-exit results distinct from successful response times. Make no claim that a projected numerical trace is a complete API response. No live service, database, network or deployment is part of this test.
