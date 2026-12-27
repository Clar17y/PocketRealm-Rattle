# PocketRealm online server

**@@STATUS@@**

The original website can use one Rattle program and PostgreSQL in place of the Express API,
its workers and Redis. [Hosting instructions](../../realm/online/HOSTING.md) cover setup and shutdown.
Run a single process. Its queues, connections and live subscriptions belong to that process.

```text
website -- HTTP and live sockets --> door --> identity and route checks
                                                 |
                                  player queue and transaction
                                    /           |          \
                            typed rows    game rules    guild settlement
                                    \           |          /
                               PostgreSQL tables and receipts
                                                 |
                            after commit --> reply, live messages, mail queue
```

## What the checks establish

The build requires @@TESTS@@ passing test targets, both programs byte-for-byte equal to their verdicts,
and no verdict axiom files. The [queue rules](../../realm/online/desk/src/lib.rt) specify which job
may run and when a write may be retried. Other proofs cover selected calculations such as turn
bounds, bag space and email limits. Proofs apply to those functions under their stated assumptions.
They cannot establish SQL effects, thread scheduling, network delivery or agreement with the original.

The comparison programs check @@API@@ API refusals, @@LIVE@@ live cases, @@LETTERS@@ email bodies,
@@MAIL@@ game mail cases, @@FRIENDS@@ friendship cases and @@PVP@@ player combat cases. The [lab](../reference/README.md) replays
@@ROUTES@@ routes across @@SUITES@@ suites and @@STEPS@@ steps. @@EQUAL@@ steps match completely.
It checks parsed replies, selected headers, changes to public rows and messages in order on each
socket. It misses writes that cancel within a step and activity after its observation window.

### Trials and faults

@@SCRIPTS@@ [trial scripts](../../realm/online/trial/STORM.md) run in @@RUNS@@ fresh databases.
The trials race two requests for one player and requests for different players. They drop replies
before, during and after commit and check receipts, balances and delivery. In the mixed game trial
@@STORM@@. The small load sample uses ten clients. The 95th percentile was @@LOAD@@.
The slowest weekly job on @@WORLD@@ characters took @@WEEKLY@@ seconds. The slowest portion of a
@@SEASON@@-character season merge took @@MERGE@@ seconds. The trials do not establish capacity limits.
Long lock waits, a costly character or a large ranking scan can still miss a deadline.
In a separate [ranking trial](results/scale-sample.json) the public summary took
@@SCALE@@ characters. Each time is one read on a shared machine, excluding fixture setup.

On `eccc3c82`, [two runs](results/storm-sample.json) used @@SAMPLE_PLAYERS@@ players and seed @@SEED@@.
The first failed with two `503 BUSY` expedition reads in @@SAMPLE@@ requests. The repeat passed
@@REPEAT@@ requests. Both detected all @@CAUGHT@@ deliberate SQL faults. The retry does not erase the failure.

Earlier [storm runs](../../realm/online/trial/STORM.md) on `e427410f` included two process kills per run.
An older build returned busy errors at 200 players. Repeating a seed does not repeat thread timing.

| Players | Seed | Requests | Slowest (s) |
| ---: | ---: | ---: | ---: |
@@HISTORY@@

[Deliberate faults](controls.py) require @@PROOFS@@ edits to fail at the intended proof clause,
@@GOOD@@ harmless package edits to build and @@FAULTS@@ runtime faults to be seen. The latter change
locks, receipt recovery, read order, queue behaviour, letter delivery and the stored results of payments.
The SQL faults run after a clean check and roll back. No trial exhausts all inputs or interleavings.

## What changes

We keep the [original quirks](../reference/FINDINGS.md) that extra gift fields buy only postage,
sparring can confuse account and player IDs, and some refusals save earlier work.
**A refresh token can authorize requests until expiry, even after rotation.**
See the [account contract](../../realm/online/parts/entry/CONTRACT.md) before exposing this service.

We prevent duplicate room payments and treasury overspending. Saving a guild specialization or
winning revenge now returns success even when the original failed while encoding the saved result.
Shared players wait for each other. Private PostgreSQL rows replace Redis sessions and locks.

### Named replay differences

The [earlier runs](results/observations.json) combine the original series on `14eb5756` with the
outside suite on `eccc3c82`. The older series had 799 guards. The release check requires all @@GUARDS@@.
The [exact list](differences.json) covers @@FIELDS@@ fields at @@CHANGED@@ steps. Each entry pins a
field path, both values or their digests, and row identity where applicable. The checker rejects
extra, missing or repeated observations. Another race winner needs investigation even if totals match.

@@NAMES@@

### Limits outside those observations

There is no compression. Invalid UTF-8 and unpaired escapes can be rejected. Searches treat
wildcards literally. Withdrawal results are restricted to the owner. Host edits beyond the game
rules are refused. A boss round admits at most @@CAPACITY@@ fighters. Custom enemies need catalogue support,
training requires positive health and a defence scroll can affect magic defence too.
Pre-epoch season dates are unsupported. Some process gauges read zero. A crash can lose queued
mail or latency samples. None of these limits permits an extra replay difference.

There is no Discord bot, payment processor or push delivery. The corresponding routes expose local
state or configuration errors. Without a mail key, password recovery and verification resend report
that email is unavailable. The [sender trial](../../realm/online/mail/CONTRACT.md) uses a local
stand-in. No real mail service was called.

## Third-party code

The [Open Rattle client](../../realm/foreign/openrattle/README.md), revision `@@COMMIT@@`,
supplies PostgreSQL, TLS, certificate checks and their cryptographic operations. Mail also uses TLS.
The [Apache 2.0 licence](../../realm/foreign/openrattle/LICENSE) and [notice](../../realm/foreign/openrattle/NOTICE)
accompany the @@FILES@@ source files. Two independent automated readings covered the source.
Neither reported a backdoor. No person read every line. The build checks source hashes and recorded external
operations. The foreign libraries opt out of their own build-time proofs. This does not prove the client, its cryptography or its safety.

## Reproduce

Use the [repository toolchain](../../README.md) on Linux x86-64, Python 3.12 and unprivileged user namespaces,
a merged `/usr`, system Rust and OpenSSL, Docker and the [local reference images](../reference/README.md).
Build the compiler and reference image first. If the checkout predates the outside suite,
set `SERVER_REFERENCE` to the complete matching `online/reference` directory before any step. Use an ordinary user, a clean checkout and a filesystem
outside `/mnt`. Run from the repository root.

```sh
bash scripts/verify-server.sh
bash scripts/verify-server.sh sources replay
```

The steps are `sources prove compare trials replay faults records`. Build dependencies are fetched
before isolation. Programs run with private loopback and no host home. Each replay gets a fresh server,
including draining and degraded. The last step reads the logs in `ordered/server`, checks the same
inputs were used throughout and writes the [records](results/baseline.json) and this report.
Use `python3 -B online/server/check.py` to check a published release. For a draft, add `--draft`.
