# One paid letter, two files and a restart

A player spent their last 25 gold on a letter. We supplied the directory as it would look after the game decided to send it but before the member file showed the debit. We also supplied the state just after that debit. Both reopened with the same result. **One message reached the other player and the sender paid once.**

We repeated the two interruptions for three different sends, including a reply and a later send after deletion. The [recovery cases](../../checks/mail_restart.py) compare every resulting byte, restart again, and try an old form. They construct interrupted states explicitly. They do not simulate loss of power inside a disk controller.

[Player guide](../README.md) · [Frozen contract](../CONTRACT.md) · [Native decisions](../src/lib.rt) · [Coordinator](../../app/src/post.rt) · [Wire format](../../app/src/post_store.rt) · [Guarded storage](../../save/src/lib.rt) · [Build record](build.json)

## Where a send becomes durable

The [original service](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/friendMailService.ts) uses a database transaction for the sender's gold, delivery and folder retention. The native game has one serialized server, an exclusive directory lock, per-player campaign files and a shared mailbox. Sequentially writing the player and the letter would leave one of them ahead of the other if the program stopped between writes.

The coordinator checks the session, player name, roster, friendship, current revisions, gold and text. It prepares the full result before publication. Under the lock, the previous group, member and mailbox must still match. The pending record contains the prior mailbox, the exact prior member bytes and the command. The game then publishes the debit and replaces the pending record with the finished mailbox. It sends a success response only after those steps.

Startup checks the roster, earlier payments and the pending decision. It recomputes the debit and can finish from either the admitted old member file or the exact charged file. A third version requires intervention. An uncertain write stops the process. The sender's most recent letter number stays in their file even if neither side retains the letter. A lost mailbox therefore cannot silently reappear as a new empty folder for that player.

## Why a matching revision was insufficient

In the first application trial, changing the mailbox or group after login caused a conflict. Replacing the sender's file with another valid file of the same length and revision still allowed a send. The game had checked the newly read bytes against themselves. The repair records the actual member bytes admitted at startup and updates them only after a successful action. Repeating all three replacement cases returned 503 with the supplied directory unchanged.

The party trusts the operator and the local filesystem. The comparisons detect specific inconsistent states. They cannot secure the files against an administrator who rewrites a consistent history. The file lifecycle also assumes a single cooperating server. The results do not establish safety for several machines writing to a network share.

## Reading and retention

The sender must have an accepted friendship in either direction. Membership in the same local game is insufficient. A block ends the friendship. Reading an earlier letter remains possible unless that side has deleted it. Inbox and Sent have separate retention and visibility. The third party never receives another player's subject or body. The [stress driver](../../checks/mail_stress.py) crosses both limits and checks clipped unread counts, exact page order and next actions after a restart.

The [reference service](../../checks/mail-reference.mjs) marks an unread letter on a recipient read. Local GETs remain read-only. A form submission performs the first read. The original can accept a second deletion of an already hidden copy if the other copy remains. The local server treats a hidden copy as unavailable. Rows with no visible copy are removed. The native form trims input, rejects blank results, strips prohibited controls and checks UTF-16 lengths without cutting a surrogate pair. Only the private send route accepts a longer encoded body.

## Evidence

| Recorded check | Coverage |
|---|---|
| [Service comparison](mail_replay.json) | 899 rows across 7 histories, 55 refusals and 18 negative controls |
| [Committed changes](mail_replay.json) | 219 sends, 8 first reads and 10 deletions |
| [Recovery](mail_restart.json) | 10 checkpoints, 46 damaged states, 6 recoveries and 3 conflicts |
| [HTTP stress](mail_stress.json) | 324 pages, 182 refusals, 105 sends and 15 corruption checks |
| [Visibility at revision 117](mail_stress.json) | 100 letters, 98 Inbox copies, 99 Sent copies and 95 unread |
| [Earlier character path](arrival_compare.json) | 2 games, 4 restarts and 16 saved snapshots |

The [service comparison](../../checks/mail_replay.mjs) runs controlled player and transaction records against the pinned service. The test results include refused commands and checks for transcript corruption. The independent user-interface and HTTP runs use disposable local players and supplied starting gold. An early test save changed the gold of a character at revision one, which the game refuses. It now supplies the gold at revision two, and the game still refuses the first version.

A separate local run exercised all thirteen earlier storage tests and refused a symlink, hard link, FIFO, directory, oversized file, empty file and mixed solo directory without changing them. That run has no checked-in record. The normal campaign cap remains 65,536 bytes. Mail has a separate 34,000,000-byte bound for up to 64 accounts and both retention limits.

The native contracts check admission order, the 25-gold debit, revision increments, time order, visibility, first reads, deletion, pruning limits and window arithmetic. They do not constitute a proof of request handling or filesystem recovery. Sixteen new deliberate faults failed with concrete counterexamples. We first had to correct the expected names of three failed obligations. The [fault checks](../../checks/controls.py) also alter each failure log in four ways, and all 64 altered copies were refused. The test module also needed explicit two-entry length assertions after loops. A cleanup pass reused the already validated member and the original buffer, and shared locked file comparisons.

## Measured cost

The final game build took 664.74 seconds and reached 6,932,756 KiB. All 673 tests across 49 targets passed, including 229 application tests. The 2,682,344-byte binary matched its verification output with no outstanding axiom file. The [manifest](build.json) binds 809 inputs and the records of the [service](mail_replay.json), [recovery](mail_restart.json), [stress](mail_stress.json) and [earlier path](arrival_compare.json) checks.

We split the commands of the [full verification script](../../../scripts/verify-realm.sh) into 42 parts and ran up to 3 at once. They finished in 1,865.79 seconds. Added together, the parts ran for 5,537.19 seconds. The largest process reached 1,603,892 KiB. Together they rejected all 346 deliberate faults across the native game and completed the historical replays with the same executable.

Both timing runs completed. The last step of their script then failed because our private copy lacked an earlier release's [build record](../../tokens/results/build.json), which the table reader needs. We added that file from the same commit and computed the table from the saved samples. The executable and the samples did not change.

Builds used shared cached inputs. Development, review and repair time are excluded. The participants, roster and file histories were synthetic. No real mailbox or public service was used.

[First run](timing.json) · [Repeat](repeat.json) · [Driver](../../checks/mail_bench.py) · [Recompute the tables](check.py)

| Measurement | n per run | timing median | timing p95 | repeat median | repeat p95 |
|---|---:|---:|---:|---:|---:|
| Compose (ms) | 128 | 0.3262 | 0.4000 | 0.3326 | 0.4480 |
| Send letter (ms) | 128 | 8.4977 | 9.4543 | 9.2721 | 9.8524 |
| Inbox (ms) | 128 | 0.3474 | 0.4438 | 0.3497 | 0.4340 |
| First read (ms) | 128 | 3.0780 | 3.4138 | 3.3177 | 3.5881 |
| Delete received copy (ms) | 128 | 3.0356 | 3.3906 | 3.2946 | 3.6158 |
| Open sent copy (ms) | 128 | 0.3435 | 0.4147 | 0.3417 | 0.4616 |
| Ready (ms) | 8 | 1.7564 | 2.1992 | 1.7136 | 2.1259 |
| First login page (ms) | 8 | 2.0428 | 3.6907 | 1.9990 | 3.9977 |
| Process elapsed (ms) | 8 | 467.6094 | 487.5604 | 495.7326 | 496.4948 |
| Server peak (KiB) | 8 | 3006.0 | 3012 | 3008.0 | 3012 |

Each process sends twenty letters at 25 gold each. Four warmups leave sixteen measured cycles. In the first cycle the driver resends the same form and requires a refusal. It compares the member and mailbox files after every request, then restarts the game and checks them again. The local costs include serialized persistence. No distributed or internet latency was measured.

## Checking the merged release

Merging the Legendary family gear release changed three program inputs, `realm/app/src/badge_page.rt`, `realm/app/src/deliveries.rt` and `realm/app/src/page.rt`. The merged game built and passed its application tests. A cleanup pass then found that letters had their own copy of the calendar arithmetic already used by the API. They now share it. The pass also renamed one variable and tested one condition once instead of twice. This changed `realm/app/src/api.rt`, `realm/app/src/party.rt`, `realm/app/src/post.rt` and `realm/app/src/post_page.rt`. We built the [merged game](https://github.com/Clar17y/PocketRealm-Rattle/tree/8bcdbb3551b43e954de651db929d8bd81fc22b7f) again in a separate directory.

That build took 207.70 seconds and reached 7,094,916 KiB. Most results were already up to date from the first merged build, so this is not the time of a clean build. The shared cache supplied 1 of its 17 steps. All 232 application tests passed, and the program matched its verification output with no outstanding axiom file.

The packaged game then repeated all 44 campaign comparisons. Of the outputs, 43 matched their recorded files byte for byte. The other campaign, `arrival_compare`, passed every check, but it also hashes each page it opens and that digest changed. We compared its 263 responses from both programs. Only its 16 views of the catalog differed, because the family gear release corrected that page. The Forge [receipt cases](../../tokens/results/protected.py) still opened the exact pair the player had selected, and the [inventory check](../../forge/results/inventory.py) still showed 4, 3, 2 and 0 pairs of Rat Hide Gloves.

The [release record](release.json) lists the changed files, the rebuilt program and every digest. The [checker](check.py) compares it with this report and the recorded campaigns. It does not check the digests of the rebuilt program and the changed files. We recorded those from the build. The first merged build and the comparison of responses are only in logs that we do not publish. We did not repeat the full verification or the timings. The results above this section describe the program at the [measured revision](https://github.com/Clar17y/PocketRealm-Rattle/tree/17c8538a12adaad98b69814ea654eed641fe116d).
