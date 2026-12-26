# One friendship, two independent campaigns

We started three private local accounts. Two players changed their own characters, sent and accepted a request, then reopened the same game. **There was one durable relationship.** Both players could see it. Another player's browser could neither act for them nor open their character pages. The two character saves and the shared social record were checked separately.

[Run a private game](../README.md) · [Frozen contract](../CONTRACT.md) · [Friend decisions](../src/lib.rt) · [Roster](../../app/src/circle.rt) · [Party dispatcher](../../app/src/party.rt) · [Build record](build.json)

## The identity check that failed

Our first implementation opened member files by the character name in the saved roster. Repeating the names at startup could detect a reordered roster. Without those arguments a damaged roster could exchange two names while leaving a friendship attached to its old numeric owner. Each file still had the expected name. The wrong player could inherit the relationship.

The repaired game opens the file for the **account slot** and independently checks the character name inside it. The relationship and the file now address the same slot. The negative test swaps two roster entries and starts the server without names. It must refuse the directory before issuing any invitations.

The second defect involved replacing a session. We made a member file unreadable to the game and tried to join again. The earlier implementation consumed the invitation and replaced a working session before it knew the new page could open. The [fixed sequence](../../app/src/party.rt) validates the invitation, opens the campaign and renders the page before changing credentials. After repairing the test file, the existing client could still play. A subsequent successful replacement revoked only that client's old session.

The operator can read and replace all files. These checks detect inconsistent records. They cannot prevent a trusted host from rewriting a whole consistent history.

## What matched the original

| Recorded check | Coverage |
|---|---|
| [Original services](friend_replay.json) | 851 commands in 12 histories, 555 changes, 206 visibility checks and 78 refusals |
| [Requests and acceptance](friend_replay.json) | 240 requests, 160 acceptances, 137 block operations and 7 unblocks |
| [Private clients](friend_restart.json) | 3 players, 2 campaign writes, 17 shared revisions and 30 damaged records |
| [Solo character creation](arrival_compare.json) | 16 saved snapshots |

The [service fixture](../../checks/friend-reference.mjs) executes the pinned friend and block services with private accounts and substitute records. The [comparison](../../checks/friend_replay.mjs) checks stable identities, participants, direction, status, timestamps, visible results and refusal codes. The 555 successful operations include six removals and five declines. All sixteen deliberate transcript changes were detected.

A player may have twenty outgoing pending requests and fifty accepted friends. The accept path checks both players again. An invitation to the game grants no friendship. Either participant can end an accepted relationship. A block removes the outstanding relationship, is directional and can only be undone by the person who set it. The [search](../../app/src/circle.rt) uses the first eligible match in roster order. The original account and player identifiers are mapped to fixed local slots, one character per account.

## What a restart can establish

The [Linux HTTP cases](../../checks/friend_restart.py) use real loopback connections, independent cookie stores and a private directory. They include a race for one relationship, a lost response, a conflicting write, malformed records and a partly created world. A pending creation may finish only if previously written campaigns are identical to their expected starting bytes. An active world with a missing campaign must fail.

A relationship change replaces a single shared record. An ordinary character action replaces only that member's file. The [storage layer](../../save/src/lib.rt) locks the directory, checks the expected bytes and synchronizes the new file and directory. The process stops on a conflicting shared save or uncertain write. This experiment does not demonstrate a distributed transaction, a power failure or concurrent game-server writers.

We made two further checks by hand. They have no script or record in this repository. On 39 character pages with 93 forms we checked the player and form scope, refused another player's cookie on each page, and checked that the page body contained no invitation, session cookie or another player's form token. The search, incoming, accepted and blocked pages showed no horizontal overflow in a browser 360 pixels wide. For those pages we rendered copies from a disposable session after removing credentials and disabling form submissions. The real requests ran separately in the private HTTP test. The [session code](../../app/src/session.rt) uses the operating system random source, a monotonic one-hour lifetime and separate form and session values. The request reader checks Host, Origin and framing. Session state lives only in the process. No production password, TLS endpoint or internet identity provider was involved.

## Limits of the private server

An independent review of this release raised four limits. None of them is repaired here.

* **Another member's local server can take a session.** Browsers do not separate cookies by port. They send the game's cookie to any port on `127.0.0.1` when the address starts with the game's own path, and every member knows that path. If a player opens a page that another member serves on this computer, in the same browser profile, that member can receive the cookie and play as them. The isolation above assumes that nobody does this.
* **One slow connection holds up everyone.** The server answers one request at a time. Each read has a three-second limit, but the whole request has none. This was [repaired later](../../connections/README.md).
* **The very first write cannot be resumed.** If the process dies before its first file is in place, the next start may refuse the directory. Nobody has played in it by then. The later steps of creating a world can be resumed.
* **Two errors link to the solo character list.** It refuses a party member, but their session stays valid. After a form for another character, the menu on the same page still works. If the character's own file cannot be opened, only **Friends** and **Sign out** work until the host repairs it.

Session expiry has a unit test but no HTTP test. We did not provoke a failed directory write in the private game. Our search treats an underscore as an ordinary character. We did not run the original database query, which might treat it differently.

## Native checks and engineering cost

The [rules](../src/lib.rt) have functional checks for admission, capacities, direction, authority and relationship effects. The complete HTTP, session and filesystem flows rely on tests. Seventeen new deliberately wrong implementations were rejected, all with concrete counterexamples. The first negative run used the wrong branch labels for some goals. We corrected the expected diagnostics and checked that 68 damaged versions of those diagnostics were rejected.

The final game build took 568.29 seconds and reached 6,412,432 KiB. All 579 tests passed across 44 native targets, including 196 application tests. The 2,335,584-byte program matched its verification output without an outstanding axiom file. The [manifest](build.json) binds 740 input files. The campaign reports contain counts and digests. Disposable credentials are excluded.

The [full verification script](../../../scripts/verify-realm.sh) took 6,456.03 seconds and reached 1,595,572 KiB. It rejected all 292 deliberate faults across the native game and completed the historical replays with the same executable.

Builds used the existing compiler and action cache and could overlap other compilation. Independent workers handled the relationship rules, original comparison, private clients, rendering and cost checks. A separate access review identified the two issues above. Build times exclude that investigation and the subsequent repair work.

## Local request costs

[First run](timing.json) · [Repeat](repeat.json) · [Driver](../../checks/friends_bench.py) · [Recompute the tables](check.py)

| Measurement | n per run | timing median | timing p95 | repeat median | repeat p95 |
|---|---:|---:|---:|---:|---:|
| Search (ms) | 128 | 0.3090 | 0.3828 | 0.3004 | 0.3504 |
| Send request (ms) | 128 | 3.2584 | 3.6069 | 3.2083 | 3.4354 |
| Incoming requests (ms) | 128 | 0.2911 | 0.3455 | 0.2900 | 0.3466 |
| Accept request (ms) | 128 | 3.2548 | 3.5052 | 3.2302 | 3.4726 |
| Friends list (ms) | 128 | 0.2964 | 0.3597 | 0.2924 | 0.3617 |
| Remove friend (ms) | 128 | 3.2535 | 3.6163 | 3.2328 | 3.5891 |
| Ready (ms) | 8 | 16.2230 | 17.0495 | 15.8834 | 16.6809 |
| First login page (ms) | 8 | 16.5590 | 18.4737 | 16.1932 | 18.2195 |
| Process elapsed (ms) | 8 | 417.9816 | 425.7045 | 408.3735 | 415.8702 |
| Server peak (KiB) | 8 | 2490.0 | 2492 | 2490.0 | 2496 |

Each run used eight Linux processes on CPUs 14 and 15. In each process two of the three players changed their characters. They made 21 searches, requests and acceptances and removed twenty friendships. One friendship remained across restart. Four warmups left sixteen timed cycles per process. The last acceptance and recovery checks were outside the samples. Process elapsed time includes checks between requests. Server peak uses the process high-water mark.

The median acceptance took 3.2548 ms and 3.2302 ms. Reading the list took 0.2964 ms and 0.2924 ms. These are local requests against a small roster with serialized file replacement. The result does not predict throughput for an online service or a busy world.

## Checking the merged release

The measured game predates one repair in the Token shop release. After a protected Forge failure, that [corrected receipt](../../tokens/results/REPORT.md#checking-the-release-after-review) opens the exact copy the player selected. Merging it changed one program input here, `realm/app/src/forge_page.rt`. We built the [merged game](https://github.com/Clar17y/PocketRealm-Rattle/tree/f6aa208384ab7ae61bbda25ad50fd81373fdf564) in a separate directory and kept the measured program and its timings as they were.

The rebuild took 409.91 seconds and reached 6,212,532 KiB. It reused cached results for 489 of its 512 steps. All 196 application tests passed, and the program matched its verification output with no outstanding axiom file. The packaged game then repeated all 39 campaign comparisons, including the three private clients. Each output matched its recorded file byte for byte. The [receipt cases](../../tokens/results/protected.py) opened the exact copy, and the [inventory check](../../forge/results/inventory.py) still showed 4, 3, 2 and 0 pairs.

The [release record](release.json) lists the changed file, the rebuilt program and every digest. The [checker](check.py) compares it with this report and the recorded campaigns. It does not check the digests of the rebuilt program and the changed file. We recorded those from the build. We did not repeat the full verification or the timings. Those sections describe the program at the [measured revision](https://github.com/Clar17y/PocketRealm-Rattle/tree/642e3ed4ab93b85f2614d73d151ff648b07e7a2b).
