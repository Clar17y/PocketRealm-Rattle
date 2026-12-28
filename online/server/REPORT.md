# PocketRealm online server

**The complete run matched the listed exceptions.**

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
                            after commit --> write reply, live messages, mail queue
```

With mail enabled, the server answers a request for a password reset link without waiting for the background job.
It queues the letter only after commit.

## What the checks establish

The build requires 40 passing test targets, both programs byte-for-byte equal to their verdicts,
and no verdict axiom files. The [queue rules](../../realm/online/desk/src/lib.rt) specify which job
may run and when a write may be retried. Other proofs cover selected calculations such as turn
bounds, bag space and email limits. Proofs apply to those functions under their stated assumptions.
They cannot establish SQL effects, thread scheduling, network delivery or agreement with the original.

The [lab](../reference/README.md) replays 246 routes across 71 suites and 5715 steps.
It checks parsed replies, selected headers, changes to public rows and messages in order on each
socket. It misses writes that cancel within a step and activity after its observation window.
Replay uses `standstill` with a fixed game clock and no periodic game jobs. Live pings and timeouts still run.
Replay sets `RANKING_SECONDS=0` so each request gets a fresh ranking. The default cache lifetime is 60 seconds.
Further probes compare early refusals, routing, live messages, emails, game mail, friendships and
player combat with the original's code.

In the replay 5632 steps match completely.
The API probe checks 1592 early refusals, 3875 routing decisions and 1602 generated cases.
It skips 139 requests that need state and 32 handled before field validation.
The other probes check 1416 live cases, 1024 email bodies,
899 game mail cases, 851 friendship cases and 20918 player combat cases.

For these inputs the run counts were `sources` 1, `prove` 1, `compare` 1, `trials` 1, `replay` 1, `faults` 1.
The build of the newest `prove` run, with all proofs and tests, took 2,048 seconds in a folder with results of earlier builds, so a clean build can take longer.
Its programs `online` with 10,477,072 bytes and `standstill` with 10,358,736 bytes ran in the trials.
Replay used `standstill`. The fault checks also used modified copies of both programs.
The trials, replay and fault checks used PostgreSQL image `sha256:f2f98726820d0342055351c6e9d36e705f5bfffb3dd53ff556325114b08afb6d`.
The [speed tests](../reference/measurements/README.md) used
another build of `standstill`.

On the earlier commit `89128ba6` a build with all proofs and tests from an empty folder took 2,385 seconds. A build of
that commit in another folder gave the same two programs, byte for byte. The logs of these two builds are unpublished.

The inputs are our [sources, build rules, checks and recordings](steps.py). A run that failed or was stopped
after its preparation keeps its numbered log, and the record of the step has its digest.
Each set of inputs has its own count. Restoring earlier inputs resumes their count if the logs remain.
The compiler, the original game, Node and the Docker images are no inputs. [`common.sh`](../../scripts/common.sh), itself
an input, requires the first two at fixed commits and Node in a fixed version before each build.
The tag of the PostgreSQL image can move, so the records of the trials, the replay and the faults have its ID, which must be
the same in all three. No record names the other images of the lab or the Python, Rust and OpenSSL of the machine.
Texts and the [measured speed](../reference/measurements/README.md) are no inputs, with one exception: the record of
`sources` has the digest of the [`README.md`](../../realm/foreign/openrattle/README.md) beside the Open Rattle packages.
The check of this report and the tests read again what they need from any other text.

### Trials and faults

30 [trial scripts](steps.py) run in 58 fresh databases.
The [first page trial](../../realm/online/trial/bootstrap.py) checks that reading a valid page leaves
87 public tables unchanged. It also checks that a stale site is cleared with one receipt,
that equipped items remain accessible beyond the 200 visible items and that resources and
monster families appear in order across 9 wild zones.
The 52 [core checks](../../realm/online/trial/check.py) race requests for the same player,
cut connections before, during and after commit and verify receipts and balances.

While one player waited for a lock, another completed 50 actions. The slowest took about 13 ms.
During 1,078 actions PostgreSQL, on orders of the trial, ended 22 connections in five cuts. 1,078 of the actions
returned `200`, and the receipt count rose by the same number. 0 returned `503 BUSY`.
Each player finished with 1,000 turns minus one per success, plus zero to 30 turns.
When the database stayed unreachable, the server reported an unknown result after about 15 seconds.
The mixed game runs recorded 4 receipt probes after lost replies.
The totals include requests the clients abandoned. In those runs 40 players made 2860 requests (slowest 1.474 s), 200 players made 9648 requests (slowest 2.038 s).

The logs must contain 14 specific [recovery results](steps.py) across registration,
exploration, battle, guild settlement, mail and season transfers. The checks include a failed
transfer rolling back while another stays committed, and lost replies to the transfer and its final audit.
An optional step can fail on its own. The trials refuse a verification link, a kill announcement and
one automatic signup. They check the surviving writes, including recovery after a lost commit reply.

The [SQL trial](../../realm/online/trial/statements.py) counts the statements of 22 requests, and
the [hosting trial](near.py) those of full rosters and season transfers. The release requires exactly the
[published counts](../../realm/online/trial/STATEMENTS.md), on which the network times in the hosting instructions rest.

Ten clients share one address in the [load trial](../../realm/online/trial/measure.py).
Warm-up also counts against the request limit, so its timings cannot establish the speed of a successful read.
The trial-only spend route is exempt. The trials do not establish capacity limits.
Long lock waits, a costly character or a large ranking scan can still miss a deadline.

Of 34593 timed reads, 34593 hit the request limit.
All 6463 writes succeeded, with a 95th percentile of 4.99 ms.
In the [scale trial](../../realm/online/trial/awards_scale.py) the first public ranking summary took 19.1 ms at 1,000, 62.8 ms at 5,000, 245.3 ms at 20,000
characters. With 20,000 permanent characters the slower of its two weekly jobs took 5.479 seconds. The
[flood trial](../../realm/online/trial/awards_flood.py) compares a weekly job running alone with one running
while one address keeps asking for rankings.
Closing a separate season of the size of the scale trial took 2 requests.
The trial delayed ranking inserts during the first request and restarted the server between requests.
Merging a season of 1,000 characters took 2 requests. The slowest took 6.01 seconds.
The trial held a lock on one player during the first request.
With 3,000 characters blocked by existing bets, the server transferred the remaining
50 in 0.647 seconds of merge requests. With only blocked characters left, the next
request waited for the expedition lock and ran 14 statements without transferring anyone.
In a separate [roulette trial](../../realm/online/trial/office.py), paying 3,000 winners
took 26 statements and 0.424 seconds. The trial checked balances, payouts and new achievements.

On the earlier commit `2e673563` the public summary was slower. In an [earlier run](results/scale-sample.json) of the
scale trial it took 64.8 ms at 1,000, 657.6 ms at 5,000, 2,423.5 ms at 20,000 characters. Each time covers one read after setup.

On `eccc3c82`, [two runs](results/storm-sample.json) used 40 players and seed 51.
The first failed with two `503 BUSY` expedition reads in 1,740 attempts. The repeat passed with
1,860 attempts. Each count includes 20 abandoned sends. Both runs detected all 10 deliberate SQL faults.
The refused reads took 3.045 and 3.449 seconds. These times fit the three-second limit for a lock on a due round.
Since `e8a8c4b7` the page shows the saved state if the wait times out
(`kept` in [`rounds.py`](../../realm/online/trial/rounds.py)).

Earlier [storm runs](../../realm/online/trial/STORM.md) on `e427410f` included two process kills per run.
An older build returned busy errors at 200 players. Repeating a seed does not repeat thread timing.

| Players | Seed | HTTP attempts | Slowest (s) |
| ---: | ---: | ---: | ---: |
| 40 | 51 | 2,340 | 2.230 |
| 200 | 201 | 9,248 | 5.576 |
| 200 | 202 | 9,048 | 5.914 |

[Deliberate faults](controls.py) require 75 edits to fail at the intended proof clause,
65 harmless crate edits to build and 38 runtime faults to be seen (13 by `check.py`, 6 by `faults.py`, 1 by `mail.py`, 6 by `rounds.py`, 2 by `settle.py`, 10 by `storm.py`). The latter change
locks, receipt recovery, read order, queue behaviour, visit times, letter delivery and payments.
They also change log lines, optional writes, skill choices, rewards, skill balances, ranking fallback
and the handling of broken expeditions.
The [settlement trial](../../realm/online/trial/settle.py) must detect both a doubled treasury
reward and a level change logged before the contract that earned it. The storm faults change
stored rows after a clean check and roll back. No trial exhausts all inputs or interleavings.

### What each method found

These faults were in earlier versions of the server. The first column gives our account of how we found them.
A review is an independent automated reading of the code.
The comparison is the replay. In the browser we used the original website. The random players are programs that send
the same random requests to both servers.
We have no record of a fault that a proof found in a finished part.
The last column names what covers the fault in this release. We chose it by reading and ran only the suites `found-*`
on the older version.

| Found by | Fault | Commit with the repair | Covered today by |
| --- | --- | --- | --- |
| Review | A victory over a monster that had healed a little since the last fight was lost. | `42d78432` | `wounded` in [`battle.py`](../../realm/online/trial/battle.py) |
| Review | An item that had rolled the same bonus twice ended every fight of its wearer. | `e5d679f0` | [`gear.py`](../../realm/online/trial/gear.py) |
| Review | A large merge could time out and lose all progress. | `7b3ab18c` | `large` in [`office.py`][office] |
| Second review | A long player history could still stall a batch. | `04766171` | `backlog` in [`office.py`][office] |
| Review | All bosses that were due were played in one transaction, and so were all expeditions. | `f02fc787` | `many_bosses` and `many_runs` in [`rounds.py`](../../realm/online/trial/rounds.py) |
| Review | One player or one address could take the places of all others. | `5ba76a6b` | `crowd` in [`check.py`](../../realm/online/trial/check.py), `addresses` in [`door.py`](../../realm/online/trial/door.py) |
| Review | An administrator who had lost the role kept it until the token ended. | `4cac7bb2` | `grant` in [`check.py`](../../realm/online/trial/check.py) |
| Review | Enemies stood in the wrong order in a room with an elite one. | `aa5e8e99` | Suite `ranks` |
| Storm and review | All explorations shared one queue, and all bets another. | `fcb5a259`, `05218274` | `parallel` in [`world.py`](../../realm/online/trial/world.py), `independent_bet` in [`office.py`](../../realm/online/trial/office.py) |
| Comparison | Lists came in the wrong order. | `21880dc2`, `fdb6652e` | Suites `player` and `contracts` |
| Comparison | The potions drunk in a fight came without their effect and round. | `c00d4189` | Suite `brews` |
| Comparison | Orders of administrators for bosses and expeditions answered `404`. | `72a18b9a` | Suite `admin` |
| Browser | Eight addresses and the letters about accounts were missing. | `bb1f93db` | Suite `outside`, `letters` in [`mail.py`](../../realm/online/trial/mail.py) |
| Browser | Some answers had their fields in another order. | `811dc2c0` | [`order.py`](../../realm/online/trial/order.py) |
| Browser | A hero whose weapon asks for more skill than the hero has could not fight. | `4122b713` | [`gear.py`](../../realm/online/trial/gear.py), `arena` and `friendly_duels` in [`people.py`](../../realm/online/trial/people.py) |
| Browser | A site that an administrator had made with monsters of two zones could not be fought. | `a0e07c0e` | `spawned` in [`battle.py`](../../realm/online/trial/battle.py) |
| Random players | A hero could not fight with a reward for 5,000 kills that had got bonuses. | `ac66d5c8` | [`gear.py`](../../realm/online/trial/gear.py), `arena` and `friendly_duels` in [`people.py`](../../realm/online/trial/people.py) |
| Random players | An enemy of the expeditions could not be fought by its ID. | `3927f355` | `spiderling` in [`battle.py`](../../realm/online/trial/battle.py) |
| Random players | The log of a room left out exhaustion and potions without healing. | `d9aa9a97` | Unit tests of the [battle part](../../realm/online/parts/battle/src/rounds.rt) |
| Random players | The attacker's Arena totals by skill omitted damage over time. | `3080382c` | [Tests][people] |
| Random players | Every line in the log of an ambush called an elite monster elite. The original says it only when the monster appears. | `109f2681` | Suites `found-roads` and `found-fights` |
| Random players | A spar of two players whose IDs are also those of accounts ended in an error. | `6add538a` | Suite `found-fights` |
| Random players | An address that nobody can decode was refused before the session was asked for. | `8008ff5f`, `5f2bac51` | `check.py`, case `admission`, and suite `found-odd` |
| Random players | A fight plan with a place above 2,147,483,647 was refused before its other faults. | `e41a0c64` | Suite `found-odd` |
| Random players | Nodes that were found at the same moment came in another order. | `e40e0e4c` | Suite `found-trade` |

[office]: ../../realm/online/trial/office.py
[people]: ../../realm/online/parts/people/src/tests.rt

### Random steps

A random player follows a seed. What it asks for next depends on the dice and on the original's last answer
([how](../reference/README.md#random-walks)). We recorded 180 such walks with the original, most of them with 300 steps
or more. We replayed their 49,529 steps on the build of `b67ee3ee`, which has the repairs of all rows "Random players"
above. 95 walks had no difference. In the other 85 walks 717 steps differed.

They showed one more fault: rooms and expeditions saved the wound of Death Mark with a kind of damage that the original
leaves out. `044428e2` repairs it. We attributed the other differences to behaviour described in the server contracts.
The table counts steps by reason in the first 104 walks (26,279 steps).

| What differs | Steps |
| --- | ---: |
| A list that the original does not sort comes in another order. | 135 |
| The fighters of a boss act in another order, so blows and loot go to others. | 113 |
| The original still sends the lines of a zone to a page whose player has left it. | 93 |
| Our public summary of the rankings has no time while it is empty. | 33 |
| Our archive of a season has ranks, even if nobody had opened a ranking. | 30 |
| The original uses the first expedition fighter's action definitions to name player actions. | 19 |
| We reject host edits that raise spent and unspent attribute points above 160 in total. | 17 |
| A guild earns two badges at once, and the chat has one line for them. | 16 |
| 18 other reasons, each at one to seven steps | 45 |

A step can have two reasons. Four more walks stopped while they were recorded, because of a mistake in the walk itself.

Nine of the 180 walks are published as suites, recorded again. One of them, `walk-odd-limits`, follows a fixed list and no
dice. We chose walks without a difference, so they do not show how often one differs. For the guilds we made 38 more
recordings of 150 steps. Three had no difference, and the original repeats one of these: the tenth suite,
`walk-guild-26`. The other 35 differed at one to 15 steps for reasons of the same kinds, three also for Death Mark.

The four `found-*` suites keep short examples of faults from the walks. We saw each suite differ at the affected
steps on `a8626e42`, which lacks those repairs.

The recordings of the other walks are unpublished, and so are the logs of all walks, also those of the evening that found
the faults above.

### An evening in the browser

Twelve players and an administrator used the original's website in real browsers. A program steered them, no real people
took part. They played on the Rattle server for 55 minutes and, in another evening, on the original for 16 minutes. They
sent 62,216 requests to the Rattle server, and 5,755 of them changed something. Three restarts, two pauses of the database,
broken connections and double clicks were part of it. After each part we compared the pages with the tables. In these
comparisons we found nothing lost, no request that counted twice and nothing that the wrong player got.

The server did worse than the original in fights at a site that an administrator had made and with a weapon above the hero's
skill. Both are repaired. In single trials more buttons accepted a second click on Rattle than on the original.
While the twelve played, 19 of 282 second clicks counted on the Rattle server and 17 of 98 on the original.

A first evening on the original had ended after five minutes: the database paused for ten seconds, and the original's process
stopped. In the 16 minutes two of ten roulette rounds were never paid, because nobody looked at the wheel in the ten seconds
after their end. Two officers who bought the same upgrade at once both paid for it. Every victory against a person in the
Arena was saved and answered with an error.

The program was built on 27 December before 23:11 UTC, so it lacks the repairs `4122b713`, `a0e07c0e` and all later ones.
Its commit was not recorded.

On 28 December the same twelve players spent 62 minutes on the first released program, `online` of `d5ff6c61`.
They sent 55,510 requests, and 5,699 of them changed something. We restarted the server twice, paused the database for ten
seconds and broke connections. Again we found nothing lost, no request that counted twice and nothing that the wrong player
got. During the pause two reading requests got `503 BUSY`. Another 33 requests got 500 when two heroes spent a point: our
script had given them all 160 attribute points at once, two more came with later rewards, and the server does not calculate
with more than 160. Nobody can earn more in normal play.

That evening they also spent 51 minutes on the present version, `online` of `dc0e2c4d`. It has the same SHA-256 as
the program of the trials. With two restarts, one pause and broken connections they sent 60,875 requests, and 5,411 of them
changed something. The comparisons again found nothing wrong, and no answer had a status of 500 or above. Two pages of one
player renewed the sign-in within 20 milliseconds. The first got a new token, but the browser went on with the old one, so
the player had to sign in again. The original also accepts such a token only once
(`apps/api/src/services/authRouteService.ts`, lines 373 to 383).

The logs of these evenings are unpublished.

## What changes

We keep the [original quirks](../reference/FINDINGS.md) that extra gift fields buy only postage,
sparring can confuse account and player IDs, and some refusals save earlier work.
**A refresh token also works as an access token until it expires, 30 days by default, even after a rotation,
a logout, a change of the password or a password reset.** An open reset link stays valid for up to an hour
after a change of the address or the password. Both stay because the comparison needs the same answers.
A new `JWT_SECRET` ends all sessions of everybody at once. See the
[account contract](../../realm/online/parts/entry/CONTRACT.md) before exposing this service.

We prevent duplicate room payments and treasury overspending. Saving a guild specialization now returns success.
The original could not encode the guild's `xp` in JSON. An attacker who beats another player in the Arena now gets
the saved result. The original tried to update a missing `pvpWins` field after saving the match.
Jobs that claim the same player key wait for each other. Private PostgreSQL rows replace Redis sessions and locks.
A refused expedition order keeps its deadline. A page or the clock closes a due run with a missing
room or theme as failed. Later orders see an inactive run. If only the theme is unknown, the original
plays on with the stored enemies while a member stands, so there the group keeps a run that we end.

### Named replay differences

An [earlier run](results/observations.json) of all 71 suites on `a04b8f78`, divided among several labs, had only
differences from the [exact list](differences.json). In its default order the list has 1033 fields at 83
steps, and that run had 1027 at 82, with `casino` (stored bets) and `seasons` (season tie) in the other order.
The logs of this run and of the two storm runs above are unpublished. Their digests are in the records.
The log of a single suite without differences is one line, so its digest repeats from run to run.
A log does not name its build, so the commits are the author's word.
Each entry of the list pins a field path, both values or their digests, and row identity where applicable. The checker
rejects extra, missing or repeated observations. In four places either order is right: a tie in `seasons`, a grant and
an upgrade that meet at the treasury of a guild in `guild`, the messages about two simultaneous bets in `casino`,
and the same two bets in the list of their round.
The bet that is stored first can be confirmed last, so messages and list are independent of each other.
The replay record names each place that came out in the other order with `other_order`. Any other race
winner needs investigation.
Within a step and table, the [checker](../../realm/online/compare/named.py) matches row changes
one to one because database snapshot order can vary. Row contents, replies and live event order still matter.
The [comparison](../reference/compare.mjs) sorts `inventoryAdded` and `inventoryUpdated` in both replies in every suite.
On an equipment swap both servers list the newly equipped item first and the displaced item second.
Replay would miss a reversal. Another item, quantity or number of items is still a difference.

The table gives the reasons. In `seasons` the two characters tie in every recorded category.
[Standings](../../realm/online/parts/office/src/rewards.rt) break ties by descending player ID.
Registration assigns random UUIDs. Either character can lead, but every category in both archive rows
and the account reply must agree on the order.
The comparison maps generated IDs to recorded IDs, so the deltas alone cannot verify their original byte order.

| Suite | Step | Why it differs |
| --- | --- | --- |
| `baglimits` | `mine-node-race` | Both miners act in sequence after the last potion. Two yields and two payments persist. |
| `baglimits` | `use-hp-race` | The second potion heals four HP and removes the final dose. |
| `baglimits` | `repair-item-race` | The second repair sees full durability and has no cost. |
| `boss` | `boss-get-triggers-round-resolution` | World defeat and personal badges pass the two zone announcements during membership checks. Pairing by message position rotates the same chat IDs. |
| `bossfall` | `finish-wolf-1-resolve` | World defeat and personal badges pass the two zone announcements during membership checks. Pairing by message position rotates the same chat IDs. |
| `casino` | `roulette-round-after-bets` | The round lists the same two wagers in the order in which they were stored. If AmberOak's came first, nothing differs. Both amounts and all subsequent bets match. |
| `casino` | `race-roulette-bets` | Two simultaneous bets, 100 gold on red by AmberOak and 100 on black by BirchLeaf, can commit in either order. Everybody sees both, and the first badge of the first player arrives before the second bet. |
| `closed` | `resolution-busy` | No Redis resolver lock blocks settlement. First request spins 28 and sends the result. |
| `closed` | `settle` | Spin 28 already paid, skipping the later spin of 33, its payouts and event. |
| `closed` | `show-result` | The display retains spin 28. |
| `closed` | `results` | The history retains spin 28. |
| `closed` | `bet-busy` | The late bet sees betting closed after settlement. |
| `closed` | `bad-loot` | The malformed Redis session has no corresponding stored loot. |
| `closed` | `bad-loot-restored` | The repeated claim still sees no session. |
| `contention` | `competing-turns` | Three serialized exchanges spend 10, 11 and 12 turns in that order. Only the two intermediate replies change. Final gold and turns agree. |
| `craftlimits` | `salvage-batch-race` | The first caller salvages the batch. The other finds no eligible items. |
| `craftlimits` | `salvage-race` | The first caller salvages the item. The other sees a missing item. |
| `craftlimits` | `forge-reroll-sacrifice-race` | The second reroll sees the consumed sacrifice missing. |
| `craftlimits` | `forge-upgrade-sacrifice-race` | The second upgrade sees the consumed sacrifice missing. |
| `expedition` | `expedition-no-room-auto` | A refused auto-resolve keeps the deadline so the clock can end a broken run. The original clears it before reporting NO_ROOM. |
| `found-odd` | `too-large` | A fight plan with a place above 2147483647 is refused before anything is written. The original fails at the database. |
| `found-odd` | `change` | The same place in a change of the plan. |
| `friends` | `friends-block-c-blocks-a` | Blocking removes the single pending request, leaving no reverse row to delete. |
| `friends` | `friends-request-mutual-race` | Only one direction is pending. The second sender sees ALREADY_PENDING. |
| `guild` | `guild-admin-treasury-vs-upgrade-race` | An administrator grants 5,000 turns to a treasury of 3,000 while the leader asks for an upgrade for 8,000. In the recorded order the upgrade comes first and is refused, and nothing differs. If the grant comes first, the upgrade succeeds and leaves zero. |
| `guild` | `guild-disband-a` | Disband cannot delete the refused upgrade or its log. |
| `guild` | `guild-upgrade-treasury-race` | Only one upgrade can spend the last 5,000 turns. The other is refused. |
| `guild` | `guild-spec-respec-a` | The changed specialization is returned with string XP and status 200. |
| `guild` | `guild-spec-select-a` | The saved specialization is returned with string XP and status 200. |
| `interruptions` | `auto-wipe` | Auto-resolve refuses the already failed run. The original clears the deadline before reporting NO_THEMES. |
| `interruptions` | `force-wipe` | Force-round refuses a run already closed by the due step. The original tries the retired theme again. |
| `interruptions` | `cannot-read-start` | Invalid Redis data cannot block starting a database session and allocating skills. |
| `interruptions` | `cannot-read-round` | The database session advances one round despite the Redis fault. |
| `interruptions` | `check-room` | The failed expedition and its knocked-out member are visible after the due step. The original tries the retired theme again. |
| `interruptions` | `check-due` | The page closes the due expedition with a retired theme, logs one failure and reports no active run. The original returns NO_THEMES and leaves it due. |
| `interruptions` | `resumed` | The saved first round resumes with its damage, resources and log. Skills already exist. |
| `outside` | `link`, `link-again` | A code no bot issued gets an invalid-code reply instead of a missing-key error. |
| `pvp` | `challenge-revenge-b-vs-a` | A saved victory returns 200. |
| `pvp` | `notif-read-all-c` | Both images of the acknowledged match retain the updated starting rating. |
| `pvp` | `race-challenge-c` | The second match sees rating 1015. Both wins count. Three former zone members miss the Gladiator message. |
| `quests` | `quests-list-b`, `quests-list-init`, `quests-list-repeat`, `reroll-daily` | Daily quests use consecutive milliseconds to keep their draw order. The reference clock gives all three the same time. |
| `rechecks` | `abandon-in-progress` | Resolution holds the actor through settlement. Abandonment cannot interrupt the second read. |
| `recovery` | `repair-outfit-twice` | After the extra rest one repair spends fifty turns. The second finds no damage. |
| `recovery` | `recover-twice` | Only the first queued request recovers. The other sees NOT_RECOVERING. |
| `recovery` | `resolve-twice` | The first seed clears the room. The second sees the site already deleted. |
| `recovery` | `rest-twice` | The second rest spends ten more turns and heals twenty more HP. |
| `rooms` | `concurrent-round-3` | Holding the bank lets the third round settle and grant loot. |
| `rooms` | `concurrent-check` | The check sees one more XP and no active site after settlement. |
| `seasons` | `admin-seasons-merge-1`, `auth-season-archives-a` | All 17 tied categories were archived at season end. B is first, A second, including A's account view. The recording had no cached ranks. |
| `spar` | `contended-spar` | The locked bank allows the spar, initializes skills and spends 200 turns. |
| `spar` | `fight` | The next fight inherits initialized skills and 200 fewer turns. |
| `tavern` | `discover-neighbors` | The actor receives the exploration achievement before the discovery message. NPC responses are unchanged. |
| `versions` | `pvp-challenge-a-vs-b` | BirchLeaf already announced Dedicated after the contested craft. The same achievement cooldown suppresses both Gladiator chat rows. |
| `versions` | `admin-admin-turns-grant`, `boss-boss-signup-concurrent-ab`, `casino-exchange-success-a`, `combat-auto-resolve-room-1`, `combat-start-melee-victory`, `crafting-craft-no-turns`, `crafting-forge-reroll-no-turns-retry-3`, `crafting-salvage-batch-no-turns`, `crafting-salvage-no-turns-retry-2`, `expedition-expedition-recover-ko-success-retry-2`, `expedition-expedition-signup-2-b-retry-3`, `forage-hp-recover-success-retry-3`, `forage-hp-rest-success`, `forage-mine-partial`, `forage-resources-rest-stamina-retry-2`, `guild-guild-create-a`, `guild-guild-project-turns-player-a`, `inventory-repair-damaged-retry-2`, `inventory-repair-equipped-damaged`, `player-skillpoints-respec-success-retry-2`, `pvp-challenge-a-vs-b-retry-2`, `pvp-scout-b`, `quests-ach-claim-turns-retry-2`, `travel-explore` | The bank lock lets the action finish while other clients write. The original ran out of retries. |
| `versions` | `travel-wild-travel` | The bank lock lets the action finish while other clients write. The original ran out of retries. Since `109f2681` the ambush log in `events` and `activity_logs` names the monster without its role. Since `29edbda6` the comparison sorts the new items in `stateUpdates`. |
| `versions` | `crafting-forge-upgrade-no-turns-retry-3` | The bank lock lets the action finish while other clients write. The original ran out of retries. The two unchanged sacrifice identities appear in reversed deletion order in this run. |

### Limits outside those observations

Automated readers compared the first version at `0372c6b1` with 2,402 unit tests of the original and found
[54 more differences](../original_tests/README.md). The first assessment was that
30 of them are better in the original. A player can meet 15 of the 54 in normal play.
The [33 repairs](../original_tests/README.md#repaired-since-the-first-version) cover 32 entries and
include continuing a manual room fight after round 1,000 while both sides live. The original tests have
not been run against this server. The repair list names the server trials that cover each change.

In a separate [browser test](results/website-sample.json), the unchanged website passed the same
87 steps and 80 checks of prices, rewards and balances on both servers.
That run used an earlier build without proofs. The release script does not run the browser.

- 32 of the 278 addresses of the original are not served and answer 404:
  30 for Discord, the callback of the payment service and `GET /admin/premium/purchases/:playerId`,
  where the original answers 200 with a list of purchases. The [inventory](../reference/recordings/routes.json)
  lists them under `excluded`. The website calls none of these routes. The purchase lookup is for administrators.
- Unknown addresses under `/admin` return 404 for everyone. The original checks access
  first and returned 403 for a signed-in player without the role.
- After `session:revoked`, the WebSocket closes with code 1000. The original sent no code.
- A [kept ranking](../../realm/online/parts/awards/CONTRACT.md) normally refreshes on the first request after
  60 seconds. The viewer's own rank can be newer, so the website can mark a neighbour's row as the player's own.
  If the read fails, the server can show an older public page with its original time and no private rank.
  The [trial of kept pages](../../realm/online/trial/awards_kept.py) covers their age and that a payout, the end of a
  season, the evaluation of its rewards and its merge drop them.
- [Equipment slots](../../realm/online/parts/goods/CONTRACT.md) follow physical row order.
  The original does not specify an order. Updating a slot can move it.

The [guild grant and upgrade race](../../realm/online/parts/hall/CONTRACT.md) can also finish in
the opposite order. The list names both for `guild-admin-treasury-vs-upgrade-race`.
The [world clock](../../realm/online/parts/world/CONTRACT.md) survives restarts. Exploration can
skip a discovery when the clock is busy. [Season closure](../../realm/online/parts/office/CONTRACT.md)
can take several requests. Each character transfer commits separately. A failed transfer can be
retried. Public rankings reflect the remaining characters while archives keep the end-time ranks.

There is no compression. Invalid UTF-8 and unpaired escapes can be rejected.
Guild search treats `%` and `_` literally. Combat history treats them as wildcards.
Withdrawal results are restricted to the owner. Host edits beyond the game
rules are refused. More than 160 points in Vitality alone prevent loading, rest and travel.
The database check reports negative prices for recipes and journeys. A boss round admits at most 64 fighters.
Custom enemies need catalogue support,
training requires positive health and a defence scroll can affect magic defence too.
Pre-epoch season dates are unsupported. Some process gauges read zero. A crash can lose queued
mail or latency samples. None of these limits permits an extra replay difference.

There is no Discord bot, payment processor or push delivery. The website calls nine routes across these services.
Four cover premium features including status, three handle push subscriptions and two handle Discord links.
Status, purchase history and push subscriptions use local data.
For an existing player, valid checkout and confirmation requests return `503 STRIPE_NOT_CONFIGURED`.
The server rejects even well-formed Discord link codes with `400 DISCORD_LINK_CODE_INVALID`.
Without a mail key, password recovery and verification resend report
that email is unavailable. The [sender trial](../../realm/online/mail/CONTRACT.md) uses a local
stand-in. No real mail service was called.

## Third-party code

The [Open Rattle packages](../../realm/foreign/openrattle/README.md) at revision `f9cd6f89d1423695806cc7320c71807d98fb471c`
come with the [Apache 2.0 licence](../../realm/foreign/openrattle/LICENSE) and
[notice](../../realm/foreign/openrattle/NOTICE). Two independent automated reviews of the 73 files
reported no backdoor. No person read every line. The reviews and the log of the first isolated runs are unpublished.
The release check compares the source and build file hashes, recorded external operations and direct dependencies.
The foreign libraries disable their own build-time proofs. Their correctness and safety remain unproved.

| File under `realm/online` | Package | Use |
|---|---|---|
| [`base/src/lib.rt`](../../realm/online/base/src/lib.rt) | `postgres` | Database sessions, queries and certificate roots |
| [`mail/src/transport.rt`](../../realm/online/mail/src/transport.rt) | `tls`, `x509` | Encrypted mail delivery and server certificate checks |
| [`parts/entry/src/links.rt`](../../realm/online/parts/entry/src/links.rt) | `crypto` | Random verification and password reset links and letter keys |
| [`parts/entry/src/lib.rt`](../../realm/online/parts/entry/src/lib.rt) | `crypto` | Random password salts |
| [`parts/entry/src/identity.rt`](../../realm/online/parts/entry/src/identity.rt) | `crypto` | Random identifier in refresh tokens |
| [`live/bridge/src/lib.rt`](../../realm/online/live/bridge/src/lib.rt) | `crypto` | Random live session and socket IDs |
| [`door/src/policy.rt`](../../realm/online/door/src/policy.rt) | `crypto` | Random HTTP request IDs |
| [`app/src/lib.rt`](../../realm/online/app/src/lib.rt) | `crypto` | Fallback request IDs |
| [`app/src/chat.rt`](../../realm/online/app/src/chat.rt) | `crypto` | Random IDs for pinned messages |
| [`app/src/main.rt`](../../realm/online/app/src/main.rt) | `crypto` | Random seeds for game draws |
| [`door/src/wire.rt`](../../realm/online/door/src/wire.rt) | `crypto` | SHA-1 for HTTP entity tags |
| [`parts/office/src/support.rt`](../../realm/online/parts/office/src/support.rt) | `crypto` | Random public ticket IDs |
| [`rows/common/src/write.rt`](../../realm/online/rows/common/src/write.rt) | `crypto` | Random bytes for row IDs |
| [`shared/news/src/lib.rt`](../../realm/online/shared/news/src/lib.rt) | `crypto` | Friendship, block, cooldown, loot UUIDs |

## Reproduce

Use the [repository toolchain](../../README.md) on Linux x86-64, Python 3.12 and unprivileged user namespaces,
a merged `/usr`, system Rust and OpenSSL, Docker and the [local reference images](../reference/README.md).
Build the compiler and reference image first. If the checkout predates the ranks suite,
set `SERVER_REFERENCE` to the complete matching `online/reference` directory before any step.
Use an ordinary user, a clean checkout and a filesystem outside `/mnt`. Run from the repository root.

```sh
bash scripts/verify-server.sh
bash scripts/verify-server.sh sources replay
```

The steps are `sources prove compare trials replay faults records`. `SERVER_JOBS` sets how many build steps
run at a time, three by default. Set `SERVER_WORK` to an existing folder outside `/mnt` to keep the Bazel cache
in its subfolder `pocketrealm-verify`. Each requested step runs again. Only one run at a time can use the folder.
The script marks this subfolder with the file `made-by-verify-server` and refuses a link or files without that mark.
Build dependencies are fetched before isolation. Programs run with private loopback and no host home.
Each replay gets a fresh server, including draining and degraded.
`sources` also runs the tests of the comparison and of this check and looks at the generated files.
Each run of the first six steps has a numbered log under `ordered/server`, grouped by input digest.
Logging starts after preparation, so a failed download before the build leaves no log.
`records` checks that the latest runs of all six steps passed with the same inputs.
It writes the [records](results/baseline.json) and this report without a numbered log of its own.
Use `python3 -B online/server/check.py` to check a published release. For a draft, add `--draft`.
