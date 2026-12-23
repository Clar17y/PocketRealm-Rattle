# The first playable Rattle application

**PocketRealm’s town, recovery, rest and training ran in a browser against one native Linux process.** The program handled requests, ran the game rules, generated HTML, served the original art and wrote the local save. We used TypeScript to check the results. It was absent from the running game.

[Play and reproduce](../README.md) · [Scope](../CONTRACT.md) · [Builds and inputs](build.json) · [Service evidence](compare.json) · [Training evidence](fights.json) · [Failure tests](lifecycle.json)

## From a button to a saved result

On a fresh game we recovered for 125 turns and rested for ten. The bank changed from the displayed 64,800 to 64,675 and then 64,665. The second action left 61 of 125 health, 71 of 103 stamina and 37 of 53 mana on the fixed clock. Choosing Venomous Strike and Ward against the Forest Spider produced an 11-round defeat, 24 damage dealt and 31 random draws. The same battle log survived a server restart. We checked the desktop and phone layouts with the browser. These are synthetic characters with fixed statistics and a predetermined bestiary.

In the [earlier calculator replacement](../../turnbridge/results/REPORT.md) a failed wait calculation after an accepted update could leave the caller without a receipt. Repeating the request charged twice in that fixture. Here, the [server](../app/src/main.rt) prepares the next state and renders the full response before replacing the saved bytes. An old form cannot authorize a second write at the new revision.

The [lifecycle tests](../checks/lifecycle.py) sent two submissions for the same revision. One succeeded and the other returned HTTP 409. Another client submitted a valid change and closed without reading its response. The test observed the saved bytes, restarted the application and repeated that submission. The replay was stale and left the accepted balance alone. A third test compared the same stored fight on either side of a restart and enforced the 60-second cooldown at 59,999 and 60,000 ms. The server processes connections sequentially. This is evidence about one local owner, not distributed transactions.

We then simulated a writer that ignored the advisory lock. Replacing the save with another valid snapshot before submission produced HTTP 409 and preserved that snapshot. Replacing it with an empty file produced HTTP 500 and preserved the file for diagnosis. The server stopped in both cases. We also corrected the handling of a clock earlier than the saved fight. An otherwise intact save now reports a clock error instead of corruption.

The [file tests](../save/test_localsave.py) exercised nine groups, including concurrent ownership, lock release after process death, stale writes, malformed files, restart, payload limits and pre-rename errors. Saving uses an exclusive lock, an expected-byte comparison, a new file, sync, rename and directory sync. A failed final sync is indeterminate and stops the game. We did not inject kernel write or sync failures or simulate power loss. The directory and local user are trusted.

## Comparison with PocketRealm

The [reference](../checks/services.mjs) loads the original turn, HP and resource services by pinned Git object and supplies synthetic storage. The [comparison](../checks/compare.py) starts the Rattle executable for 276 games. Each service sequence uses a controlled clock, a free, active or expiring entitlement, vitality five, skill levels one, zero equipment bonuses and no guild tax. It checks three read responses, action status and error code, and the entire resulting snapshot including timestamps and fractional turns. Rejected inputs leave the earlier bytes, inode and modification time intact.

| Disposition | Count | Breakdown |
|---|---:|---|
| Accepted | 185 | 63 combined rests, 40 stamina rests, 38 mana rests, 44 recoveries |
| Refused | 113 | 73 insufficient, 18 selected resource full, 10 fully rested, six recovering, six not recovering |

All **298** actions agreed. The first test harness mapped two pool-specific refusal names to one original code. The version measured here uses the original `RESOURCE_FULL` and HTTP 400 directly. It needs no name translation. Zod validation, production authentication, actual database isolation, external player effects and other branches of the services are outside this check.

[Training replay](../checks/training.mjs) ran the pinned template combat engine and the compiled Rattle simulator with identical recorded draws. We exercised three opponents, all 144 pairs of slots, eight seeds, and four extra fights alternating long and short traces. All 3,460 fights matched across 100,677 rounds and 202,367 draw reads. The outcomes were 1,495 victories, 1,571 defeats and 394 draws. Each comparison checked the result, length, draw cursor, total damage and fourteen fields in every active round. The roster, the two-slot templates, the random generator and 0.5 hit probabilities are controlled inputs. We have not reproduced the original player-stat builder or every combat configuration.

## Local response times

The [driver](../checks/bench.py) measured complete HTTP requests over loopback using a Python client and one new TCP connection per request. Each request includes the response body. The timer stops before validating that body. All four operations ran in rotating order, with four warmup cycles and sixteen measured cycles per server process. Each series has eight processes, or 128 observations per row. Time is in milliseconds. The 95th percentile uses the nearest rank.

| Operation | First median | First p95 | Repeat median | Repeat p95 |
|---|---:|---:|---:|---:|
| Turn state | 0.2471 | 0.3333 | 0.2413 | 0.3327 |
| Town page | 0.2488 | 0.3653 | 0.2437 | 0.3377 |
| Rest and save | 3.0160 | 3.3809 | 2.9919 | 3.2861 |
| Replay page | 0.2953 | 0.3777 | 0.2942 | 0.4179 |

[First run](timing.json) · [Repeat](repeat.json)

The rest request spends one turn, renders the updated page and commits the save. The replay reconstructs an 11-round battle. The browser does not fetch styles or images in this experiment. The clock stays fixed and the client operates sequentially. The rest measurement includes durable file operations, but the design does not isolate their individual costs.

| Process measure | First median (range) | Repeat median (range) |
|---|---:|---:|
| Ready | 3.209 (3.134–4.026) | 3.265 (3.118–4.148) |
| First town response | 3.506 (3.447–5.593) | 3.578 (3.418–5.430) |
| Server peak KiB | 500.000 (496.000–508.000) | 500.000 (496.000–504.000) |

Ready time starts before launching the process and includes creating the first save, binding the listener and receiving the announced port. First response time starts at that same point. An [earlier build](https://github.com/Clar17y/PocketRealm-Rattle/blob/4bca98fb8031f02c898683d99d8fd57c5ca4045e/realm/results/REPORT.md) took 19.209 ms on its first start. Keep that observation in mind when interpreting eight launches. Peak is the server’s own Linux VmHWM, sampled after the last request before shutdown. It is an approximate process counter. It excludes the client, browser and filesystem cache. Samples within each process are related.

These times describe one machine, a small local save and no network or database round trip outside the machine. The original service study timed a batch of 20 mock scenarios. It is not a matched baseline for these HTTP requests. We have no measured end-to-end advantage over the deployed game.

## What is proved

The new [revision gate](../gate/src/lib.rt) proves that an authorized revision advances once, stays in range and cannot match the consumed token. A rejected decision preserves the revision. The application calls this gate with eligibility set to one. It separately checks resource and training rules and discards a proposed revision if an action is refused. The eligibility branch is tested in the gate itself. [Five changes](../checks/controls.py) missed their exact obligations and all 20 damaged diagnostics were refused. Reusing a revision and overwriting a stale one gave solver witnesses. The other three were missed proofs. A reordered comparison passed. We observed the same pattern on two builds.

The application uses the checked [bank](../../bank/README.md), [pool](../../resources/README.md) and [battle](../../battle/README.md) kernels. The [rest library](../rest/src/lib.rt) also verifies totality and establishes the preconditions of its calls. HTTP, the user interface and filesystem I/O use Rattle’s Rust dialect and its standard library. They are compiled by Rattle. Safety checks on those modules do not prove functional correctness, termination or crash recovery. The [toolchain assumptions](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md) still apply.

## Cost and corrections

The [record](build.json) lists six integrated attempts. Earlier isolated training work needed a corrected contract expression and bounds on test accesses. The first integration still lacked a preserved length on a reused test buffer. After that postcondition, a native test expected fewer than 20 rounds. The original engine and Rattle both produced 23. We kept that assertion at 23 and used another seed for a verified two-round fixture. The first browser test then exposed an issue outside all those proofs. The no-referrer policy erased the origin on form submissions. Switching to a same-origin policy preserved the correct origin while the server continued to reject missing, null and foreign origins.

The final cached five-target test and three-target build command took 21.09 seconds and peaked at 1,678,664 KiB. The checked, whole-program O3 executable was 378,304 bytes and matched its verdict. No unproved modules, fallback optimization or additional axioms were enabled. The integrated verification script took 115.81 seconds on the first version and 102.98 seconds after the clock correction and additional failure checks. We counted 33 native tests across the five targets. The initial HTTP and storage assignments took roughly 627 and 535 seconds. Two other implementation workers stopped on quota after writing the first candidates. We retained their code and diagnostics and finished the integration. These elapsed times overlap and include queue waits. They do not measure human effort or show a development productivity advantage.
