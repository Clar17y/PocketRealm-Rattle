# Calling a native duel worker from Node

A long-lived Rattle worker returned a complete numerical battle trace in about **33 microseconds per fight** when called one at a time. Batches of 64 brought that down to about **five microseconds**. An equivalent calculation in the Node process still took less time. [See both timing series, the original game and the Rust control](results/REPORT.md).

The [contract](CONTRACT.md) and [formal rules](specs/Lib.antt) were frozen at `b925b43` before the [implementation](src/lib.rt) at `1069dff`. The [word proof](proofs/Lib.antt) establishes a round trip for every unsigned 32-bit word. The library also checks frame limits, input fields and which words to return from a full result. The [Rattle worker](worker.rt) and [Rust control](worker.rs) reuse the [duel](../duel/README.md) algorithms. The caller allocates the input tape, so this measures an explicit binary protocol under controlled conditions.

## Reproduce on Linux

Use the [root setup](../README.md) with the pinned game and Rattle compiler, Bazel, Python 3.11 or newer, Node 24.24.0, rustc and `taskset`. Verification prepares the executables and the local numeric control in `ordered/bridge`. Run it before benchmarking.

```sh
bash scripts/verify-bridge.sh
bash scripts/benchmark-bridge.sh
python3 -B bridge/results/check.py ordered/bridge --verify-sources
```

Use `python3 -B bridge/results/check.py` to audit the two saved series and the published tables without a compiler. For the archived samples, add `--verify-sources` at [the measured revision](https://github.com/Clar17y/PocketRealm-Rattle/tree/b23f45e0b12d72db3b7dd8e267d0b735285a0f85). The shared damage library later gained a helper for the [full battle proof](../battle/README.md). The [staging script](stage.py) checks the earlier source hashes, copies the original battle functions into a temporary binary package with the new transport, and requires an identical O3 verdict and executable. It imports no game logic from the network.

## Try one batch after verification

The [client](client.mjs) accepts one to 128 consecutive 822-word inputs in a `Uint16Array`. Mode 0 returns a summary and mode 1 a numerical trace. Only one call may be in flight. Rejecting an invalid or busy call leaves the active client usable. After a timeout, in-flight cancellation or protocol failure, close the client and create a new one. Supply a trusted local executable.

```js
import { DuelWorker } from './bridge/client.mjs';
import { corpus, size } from './bridge/corpus.mjs';

const worker = new DuelWorker('./ordered/bridge/rattle');
try {
  const pair = corpus('battle').input.subarray(0, 2 * size);
  const [first, second] = await worker.run(pair, 0, { timeoutMs: 10000 });
  console.log(first, second);
} finally {
  await worker.close();
}
```

The [tests](client.test.mjs) exercise failure and recovery against a synthetic peer. The [integration checks](integration.mjs) use both real child programs. The process lifecycle, wire framing implementation and duel loop have empirical coverage. The proof of numerical rules does not establish their full correctness. No running game or production data is used.
