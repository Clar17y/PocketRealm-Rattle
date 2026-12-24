# One paid letter, two files and a restart

A player spent their last 25 gold on a letter. We supplied the directory as it would look after the game decided to send it but before the member file showed the debit. We also supplied the state just after that debit. Both reopened with the same result. **One message reached the other player and the sender paid once.**

We repeated the two interruptions for three different sends, including a reply and a later send after deletion. The [recovery cases](../../checks/mail_restart.py) compare every resulting byte, restart again, and try an old form. They construct interrupted states explicitly. No test stops the program between two writes or simulates loss of power inside a disk controller.

[Player guide](../README.md) · [Frozen contract](../CONTRACT.md) · [Native decisions](../src/lib.rt) · [Coordinator](../../app/src/post.rt) · [Wire format](../../app/src/post_store.rt) · [Guarded storage](../../save/src/lib.rt) · [Build record](build.json)

## Where a send becomes durable

The [original service](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/friendMailService.ts) uses a database transaction for the sender's gold, delivery and folder retention. The native game has one serialized server, an exclusive directory lock, per-player campaign files and a shared mailbox. Sequentially writing the player and the letter would leave one of them ahead of the other if the program stopped between writes.

The coordinator checks the session, player name, roster, friendship, gold and text. The form names the last letter this player sent, so a form that has already paid is out of date. The coordinator prepares the full result before publication. Under the lock, the previous group, member and mailbox must still match. The pending record contains the prior mailbox, the exact prior member bytes and the command. The game then publishes the debit and replaces the pending record with the finished mailbox. It sends a success response only after those steps.

Startup checks the roster, earlier payments and the pending decision. It recomputes the debit and can finish from either the admitted old member file or the exact charged file. A third version requires intervention. An uncertain write stops the process. The number of the sender's last letter stays in their file even if neither side retains the letter. If the mailbox is lost after that, the game refuses to start.

## Why a matching revision was insufficient

In the first application trial, changing the mailbox or group after login caused a conflict. Replacing the sender's file with another valid file of the same length and revision still allowed a send. The game had checked the newly read bytes against themselves. The repair records the actual member bytes admitted at startup and updates them only after a successful action. Repeating all three replacement cases returned 503 with the supplied directory unchanged.

The party trusts the operator and the local filesystem. The comparisons detect specific inconsistent states. They cannot secure the files against an administrator who rewrites a consistent history. Restoring a mailbox copied after everyone's last send passes these checks. It can bring back deleted letters or mark read ones unread, but it can't refund any gold. A careful change to the text of a letter still waiting in the pending record would be delivered. The file lifecycle also assumes a single cooperating server. The results do not establish safety for several machines writing to a network share.

## Two faults that every check had passed

An independent reviewer read the first finished release, which had passed all its tests and comparisons. The reviewer found no way to send an unpaid letter, pay twice or read someone else's mail, but did find two faults in the game. The third finding was a gap in this report, which didn't say where our text rules differ from the original's. [Reading and retention](#reading-and-retention) now does.

**The game could refuse a letter the browser had accepted.** A browser counts a line break as one character against the limit and submits it as two. The game counted both. It refused a message of 1,000 characters with one line break. One of our test letters did contain a line break, but it was far from the limit. The game now turns each break into a single line feed before it counts. The stress check sends 1,000 units with 49 breaks exactly as a browser would, and the game refuses one unit more.

**Other people's mail left a trace in every form.** Each form carried the revision of the shared mailbox, which changed whenever anyone sent, opened or deleted a letter. A player could watch that number to see that others were writing. If it changed while a player was typing, the game refused the finished letter as out of date. Our first repair put the version of the sender's character in the form. That would still have refused a letter after any other action in the sender's own game. The form now carries only the number of the sender's last letter. The recipient's forms for opening and deleting say only whether that copy has been read. The sender's forms never do.

The stress check compares six pages of a third player before and after 51 letters between two others, and they match byte for byte. A later audit found that our own unit test could not have caught this fault, because its player had no letters and so no forms. We gave that player a friend and a letter each way. With the shared number put back into the send form, that test alone now fails.

A smaller trace remains. All letters share one count, which also rises when a letter is first opened or is deleted. A gap between the numbers of two of your own letters can show that other mail changed in between. In a group of two, it can tell you that your letter was opened or deleted. The original [tells the sender's browser](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/friendMailService.ts#L50) whether a letter was read, though its [list of sent mail](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/web/src/components/screens/MailScreen.tsx#L391) doesn't show it.

## Reading and retention

The sender must have an accepted friendship with the recipient, whichever of them asked. Membership in the same local game is insufficient. A block ends the friendship. Reading an earlier letter remains possible until that side deletes it or a full folder drops it. Inbox and Sent have separate retention and visibility. The third party never receives another player's subject or body. The [stress driver](../../checks/mail_stress.py) crosses both limits and checks clipped unread counts, exact page order and next actions after a restart.

The original marks a letter as read when its recipient fetches it. Here fetching a page changes nothing, and the **Open** form performs the first read. The original can accept a second deletion of an already hidden copy if the other copy remains. The local server treats a hidden copy as unavailable. Rows with no visible copy are removed.

The original web page trims a letter and limits its length before it sends the text. The native form does the same work on the server. It trims the text, strips prohibited controls and refuses a blank or overlong result. The original [route](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/friends.ts#L43-L44) also refuses an empty or overlong field, but it accepts outer spaces and text that is empty after cleaning. The service behind it would cut overlong text, even through a surrogate pair. The [comparison](../../checks/mail_replay.mjs) records those differences and leaves such letters out of its histories. Only the private send route accepts a longer encoded body.

## Evidence

| Recorded check | Coverage |
|---|---|
| [Service comparison](mail_replay.json) | 899 rows across 7 histories, 55 refusals and 18 negative controls |
| [Committed changes](mail_replay.json) | 219 sends, 8 first reads and 10 deletions |
| [Recovery](mail_restart.json) | 10 checkpoints, 46 damaged states, 6 recoveries and 3 conflicts |
| [HTTP stress](mail_stress.json) | 324 pages, 221 refusals, 105 sends and 15 checks of the driver's own comparison |
| [Visibility at revision 117](mail_stress.json) | 100 letters, 98 Inbox copies, 99 Sent copies and 95 unread |
| [Earlier character path](arrival_compare.json) | 2 games, 4 restarts and 16 saved snapshots |

The [service comparison](../../checks/mail_replay.mjs) runs controlled player and transaction records against the pinned service. The test results include refused commands and checks for transcript corruption. The HTTP runs use disposable local players and supplied starting gold. Each run fixes its clock, and the recovery cases reopen one hour later.

A separate local run exercised all thirteen earlier storage tests and refused a symlink, hard link, FIFO, directory, oversized file, empty file and mixed solo directory without changing them. That run has no checked-in record. The normal campaign cap remains 65,536 bytes. Mail has a separate 34,000,000-byte bound for up to 64 accounts and both retention limits.

The native contracts check admission order, the 25-gold debit, revision increments, time order, visibility, first reads, deletion, pruning limits and window arithmetic. They do not constitute a proof of request handling, text cleaning or filesystem recovery. Nor do they show that startup accepts every mailbox the game can write. We found no counterexample. Sixteen new deliberate faults failed with concrete counterexamples. The [fault checks](../../checks/controls.py) also alter each failure log in four ways, and all 64 altered copies were refused.

## Measured cost

Building the [repaired game](https://github.com/Clar17y/PocketRealm-Rattle/tree/d8dd40a34fc3fed1605dad96c3bea887419ec189) took 179.94 seconds and reached 7,084,708 KiB. All 678 tests across 49 targets passed, including 234 application tests. The [build script](../../../scripts/build-realm.sh) confirmed that the 2,686,384-byte binary is the verified one and that the compiler listed no outstanding axioms. The [measured revision](https://github.com/Clar17y/PocketRealm-Rattle/tree/d1d16ea0c55b78f375887390cfbb3c26ebf13c6d) changes only the guide and a result test. Building it took 11.90 seconds, all from the cache, and gave the same binary. The [manifest](build.json) binds 809 inputs and the four observations above.

We split the commands of the [full verification script](../../../scripts/verify-realm.sh) into 42 parts and ran up to 3 at once. We ran them on the repaired game first. All groups of deliberate faults passed in that run, which took 1,603.84 seconds. The remaining part stopped at a [test of the family gear results](../../gifts/results/test_check.py). That test assumed that no later area had recorded the released pages, and Mail's record now has. The game was not at fault. We repaired the test and repeated that part alone at the measured revision. The fault results carry over because the binary is the same. The second run took 143.87 seconds, with every build and native test from the cache. Added together, the accepted parts ran for 4,598.08 seconds. The largest process reached 1,594,100 KiB. The accepted parts rejected all 346 deliberate faults across the native game and completed the historical replays with the same executable. The limit of 3 and the 64 altered failure logs come from logs that we do not publish.

Builds used shared cached inputs. Development, review and repair time are excluded. The participants, roster and file histories were synthetic. No real mailbox or public service was used. These figures describe the repaired game. An earlier complete measurement of the version before the review is superseded.

[First run](timing.json) · [Repeat](repeat.json) · [Driver](../../checks/mail_bench.py) · [Recompute the tables](check.py)

| Measurement | n per run | timing median | timing p95 | repeat median | repeat p95 |
|---|---:|---:|---:|---:|---:|
| Compose (ms) | 128 | 0.3335 | 0.3896 | 0.3285 | 0.4080 |
| Send letter (ms) | 128 | 8.3192 | 9.1362 | 8.6003 | 9.4866 |
| Inbox (ms) | 128 | 0.3495 | 0.4246 | 0.3521 | 0.4302 |
| First read (ms) | 128 | 2.9915 | 3.1738 | 3.0691 | 3.4813 |
| Delete received copy (ms) | 128 | 2.9871 | 3.1474 | 3.0534 | 3.3551 |
| Open sent copy (ms) | 128 | 0.3507 | 0.4116 | 0.3499 | 0.4240 |
| Ready (ms) | 8 | 1.8170 | 2.0478 | 1.8578 | 2.1373 |
| First login page (ms) | 8 | 2.1361 | 3.6605 | 2.1960 | 3.7094 |
| Process elapsed (ms) | 8 | 460.8729 | 467.6407 | 475.1820 | 480.7657 |
| Server peak (KiB) | 8 | 3212.0 | 3216 | 3212.0 | 3216 |

Each process sends twenty letters at 25 gold each. Four warmups leave sixteen measured cycles. In the first cycle the driver resends the same form and requires a refusal. It compares the member and mailbox files after every request, then restarts the game and checks them again. The local costs include serialized persistence. No distributed or internet latency was measured. Every send rewrites the whole mailbox twice, and this driver never holds more than twenty letters. We did not measure a mailbox near its size limit.
