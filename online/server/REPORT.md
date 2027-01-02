# PocketRealm online server

**The complete run matched the listed exceptions.**

The original website can use one Rattle program and PostgreSQL in place of the Express API,
its workers and Redis. [Hosting instructions](../../realm/online/HOSTING.md) cover setup and shutdown.
Without `SHARED_WORLD=1` one process serves one world. With it several servers can
[share a world](#several-servers-in-one-world) through Redis. The queues and connections always belong to one process.

```text
website -- HTTP and live sockets --> door --> identity and route checks
                                                 |
                                  player queue and transaction
                                    /           |          \
                            typed rows    game rules    guild settlement
                                    \           |          /
                               PostgreSQL tables and receipts
                                                 |
                            after commit --> reply, live messages, mail, push and support queues
```

With mail enabled, the server answers a request for a password reset link without waiting for the background job.
It queues the letter only after commit.

## What the checks establish

The build requires 66 passing test targets, each server and bot program byte-for-byte equal to its verdict,
and no verdict axiom files. The [queue rules](../../realm/online/desk/src/lib.rt) specify which job
may run and when a write may be retried. Other proofs cover selected calculations such as turn
bounds, bag space and email limits. Proofs apply to those functions under their stated assumptions.
They cannot establish SQL effects, thread scheduling, network delivery or agreement with the original.

The [route inventory](../reference/recordings/routes.json) covers 278 addresses, including the ones
listed under `excluded` in the original comparison without service settings.
The [lab](../reference/README.md) replays 145 suites and 7118 steps.
It checks parsed replies, selected headers, changes to public rows and messages in order on each
socket. It misses writes that cancel within a step and activity after its observation window.
Replay uses `standstill` with a fixed game clock and no periodic game jobs. Live pings and timeouts still run.
Replay sets `RANKING_SECONDS=0` so each request gets a fresh ranking. The default cache lifetime is 60 seconds.
The API and live probes check early refusals, routing and live messages against recordings of the original
and generated cases. Other probes run the original's code for game mail, friendships and player combat.
The account emails are [those of the later original](../../realm/online/mail/CONTRACT.md#what-the-letters-say).
A probe compares them with emails that its code wrote.

A complete match covers the selected values after mapping IDs, sorting two inventory lists and comparing
ETags by kind. In the replay 6904 steps match completely.
The API probe checks 2099 early refusals, 4931 routing decisions and 2265 generated cases.
Of 163 requests needing state, the probe checks 4 for deferred field errors and skips the rest. It also
skips 43 handled before field validation. A complete comparison requires 2503 live cases,
48 email bodies, 899 game mail cases, 851 friendship cases and 20918 player combat cases.

The [live probe](../../realm/checks/live_compare.mjs) leaves out deliveries to outside services.
The server replay checks those separately.

For these inputs the run counts were `sources` 1, `prove` 1, `compare` 1, `trials` 1, `replay` 1, `bot` 1, `faults` 1.
The folder label tells whether the build cache folder already existed. After preparation, the latest `prove`
run, including the build, proofs, tests and program checks, took 960 seconds in a folder with results of earlier builds, so a clean build can take longer.
Its programs `online` with 12,969,896 bytes and `standstill` with 12,862,824 bytes ran in the trials.
Replay used `standstill`. The fault checks also used modified copies of both server programs.
The trials, replay, paired bot and fault checks used PostgreSQL image `sha256:f2f98726820d0342055351c6e9d36e705f5bfffb3dd53ff556325114b08afb6d`.
In the [first speed tests](../reference/measurements/README.md) the two on Alpine ran only the original. The eight that tested
Rattle used another build of `standstill`. The [later ones](../speed/README.md) name their own program.

On the earlier commit `89128ba6` a build with all proofs and tests from an empty folder took 2,385 seconds. A build of
that commit in another folder gave the same two programs, byte for byte. The logs of these two builds are unpublished.

The inputs are our [sources, build rules, checks and recordings](steps.py). A failed or interrupted run keeps its
numbered log once opened. After a later success the published step record includes the failed logs' digests.
Each set of inputs has its own count. Restoring earlier inputs resumes their count if the logs remain.
The compiler, the original game, Node and the Docker images are no inputs. [`common.sh`](../../scripts/common.sh), itself
an input, requires the first two at fixed commits and Node in a fixed version before each build.
The tag of the PostgreSQL image can move, so every step that uses it must record the same ID.
The release records omit other images and the host's Python, Rust and OpenSSL versions. The lab records its
[images](../reference/recordings/environment.json) separately. Markdown and the
[speed measurements](../reference/measurements/README.md) do not change the run count. `sources` hashes the
Open Rattle [README](../../realm/foreign/openrattle/README.md) and the baseline hashes this report template.
The check of this report and the tests read again what they need from any other text.

### Payments, browser push and Discord

Only the 72 suites named `pay-*`, `push-*` or `discord-*` enable the local services in server replay.
They use `--services` and a local website address. The remaining suites run without those settings.
The [stand-ins](../reference/services.mjs) take the place of the payment processor, browser push services and
the Discord support triage webhook. The [bot lab](../bot/README.md) also stands in for Discord.
No real service was contacted. Replay compares selected outgoing request fields and the server's responses
to scripted or default replies.
They cannot establish delivery to a live browser or guild.

- [Champion access](../../realm/online/shared/champion/CONTRACT.md) can follow checkout confirmation,
  a signed payment event or an administrator grant. The pure rules cover the start and length of an extension,
  signature age and the retry limit. Trials check the signature over the original bytes, ownership,
  repeated and simultaneous payments and recovery when the commit reply is lost.
- [Browser push](../../realm/online/push/CONTRACT.md) sends game events to opted-in devices after commit.
  Proofs cover record layout, size and expiry decisions. Tests check encryption, recipients, removal of
  expired subscriptions and the public address restriction. The replay program permits local addresses.
  The [delivery limits](../../realm/online/push/CONTRACT.md#delivery) cover the ten newest eligible devices,
  pages of 50 players, five concurrent sends per service and rest after slow replies.
  A full queue or a restart can lose a message.
- The [Discord interface](../../realm/online/parts/discord/CONTRACT.md) links guild members to accounts and looks up
  the active character. It handles searches, duels, community experience, support tickets and notices.
  Proofs cover bounds on grants and [link and duel deadlines](../../realm/online/parts/discord/member/pure/CONTRACT.md).
  Trials exercise competing claims, repeated receipts and [support forwarding](../../realm/online/triage/CONTRACT.md)
  after commit. A lost connection can still undo a duel during the final read. The original reads after commit.

The [Discord field trial](../../realm/online/trial/outside_fields.py) matched 106 recorded field refusals,
including the error code and message.

The [joint delivery trial](../../realm/online/trial/outside.py) requests the events page twice. It checks two HTTP 200
responses, one scheduled boss in the database, one browser push request and one Discord notice.
The [HTTPS queue](../../realm/online/https/CONTRACT.md) has proofs for capacity and byte limits.
Certificate checks, thread scheduling, database effects and the behaviour of outside services are tested only.
The [named differences](#named-replay-differences) below apply to server replay with and without service settings.

### Discord bot

The `bot` step requires 38 suites. First `botstandstill` answers recorded calls and handles gateway events
with a simulated game server. Then it calls the lab's relay over HTTPS, which passes the requests on to `standstill`. The lab reads
PostgreSQL snapshots. The paired comparison includes
Discord traffic, game requests and replies, website actions, changed rows and outside deliveries.
It exercises competing button presses, lost replies and restarts. A pure call expected to throw must report an error.

For [malformed replies](../../realm/online/bot/CONTRACT.md#malformed-game-replies), the lab checks
[named error messages](bot-differences.json) in place of unusable link codes or an unanswered request.
In `support-status` step 7, repeating the current status keeps the public card intact.
The game update, thread notice and private confirmation still have to match.
In `pair-notices` the server also names what the defender of a challenge wears, as a later version of the original does.
In `pair-trouble` two registrations fail and the bot keeps both cards. The first one reaches the game and only its
reply is lost. The second one never arrives. Two further polls must leave the second card alone, and the final
inspection must see both.

The lab edits temporary copies of the expected traffic and records the digests of the changed expectations.
After mapping generated IDs, requests and replies must match in order within each lane. Each competing
duel press must match from callback to final reply. The presses can finish in either order.
The comparison leaves out idle timer polls and Redis commands. Both runs reject unexpected exceptions.

The bot keeps claims in memory. A restart loses them, and the `redis-*` failure cases apply only to the original.
In `fatal` a permanent refusal ends the native bot. The comparison stops at that event and expects exit 1,
although the original continued polling. The gateway proofs cover selected reconnect decisions and retry bounds.
Message order, timing and recovery depend on the runtime comparisons.
The [deliberate runtime faults for the bot](../../realm/online/bot/trial/faults.json)
run separately from the release check. The `faults` step checks the server faults.

Two commands of the bot's program are for the host. `discordbot setup` creates the roles, channels, first messages and
AutoMod rules of a Discord server, and `discordbot emojis` uploads the duel images. In the suites `setup` and `emojis`
every request, the exit code, the output of a successful run and the settings file must equal the original, also after
a failure in the middle and a second start. The original's uploader writes a source file. The lab turns this file into
the expected line for `DISCORD_EMOJI_MAP`. Error texts are not compared.
At the end of the step `online tickets` exports support tickets as JSON lines. The original has a script for this,
but it fails after every successful query, because it loops over a page and not over the tickets of the page
(`apps/api/scripts/export-support-tickets.ts`, line 48). The recording keeps this failure. For a successful query
our output must equal what the original's own service gives for the same tickets.

The build produced `discordbot` with 2,118,888 bytes and `botstandstill` with 2,118,920 bytes.
The bot met the expectations for 424 standalone steps, 666 pure calls and 166 paired steps.
The paired comparison used named changes in 5 steps of `pair-notices` and `pair-trouble`.
The export of support tickets matched in all 20 steps.

### Several servers in one world

With `SHARED_WORLD=1` this server plays with others on the same database and the same Redis. Each of them can be this
program or the original. The [rules for a shared world](../../realm/online/SHARED.md) come from the source of the
original. They fix who may play a round, what others remember of a player and the form of each live message.
A server without this setting opens no connection to Redis.

A [laboratory](../together/README.md) starts two servers on one empty database and plays up to fourteen scenes on both at the same
time, among them casino rounds, boss and raid rounds, chat, weekly crowns, a stopped Redis and a killed server.
Two originals are its measure. The page has the [results](../together/README.md#results), with the commit of the server that
played. The reasons for what [two originals do not manage](../together/README.md#what-two-originals-do-not-manage) come
from the source, and the results show which checks failed.
The release script does not start this laboratory.

The release script runs three trials against a small Redis of their own: [the connection](../../realm/online/trial/link.py),
[the wheel, the week and the waits](../../realm/online/trial/shared_world.py) and
[bosses, raids and remembered values](../../realm/online/trial/beside.py). Of the runtime faults below 56 belong to these
three, and five of the proof faults to the [reader of live messages](../../realm/online/link/wire/CONTRACT.md). Unit tests
read messages that the original's libraries wrote. Runtime faults also test the order of logout and the
delivery of accepted chat during shutdown. The replay runs without `SHARED_WORLD`.
Some of the rules are [tested only in part](../../realm/online/SHARED.md#how-it-is-checked).

An original beside this server keeps its own weaknesses. It can pay a room twice if the same player ends a fight there
and here within hundredths of a second. It counts only its own visitors and shows a pinned note of another website to
nobody who comes later. While Redis is away one chat message can end it, and after a longer absence it has to be
restarted. The [rules](../../realm/online/SHARED.md)
name the rest. Rattle looks back one day for unpaid roulette rounds with bets.

### Shared numbers

The chance of an ambush on a road, the levels for raids, the attribute points that gear asks for, what a point of each attribute
gives, what actions cost, how much a
trip finds and how far a fight moves the ratings of the Arena are [rows of a table](../../realm/online/NUMBERS.md) that every
server of the database reads. Somebody can change them while the game runs. The strength of a raid monster comes from its row
too, as for all other monsters. The original at `49b2bb4e` has these numbers in its code, asks for no points and knows no such
table. So the replay runs without it, and this server then uses the original's numbers. The table begins with them too.

Later versions of the TypeScript server read the same table. They recorded [ten cases](../reference/later/README.md): one with
other prices, another K-factor and other chances, one with a whole raid, two with [nine attributes and the bonuses of gear](#attributes-and-the-bonuses-of-gear),
one with [raids for one player](#raids-for-one-player), one with [scenes on the road](#scenes-on-the-road), one with
[announced attacks](#announced-attacks), two in the [endless dungeon](#the-endless-dungeon) and one with the
[jewellery sets](../../realm/online/NUMBERS.md#jewellery-sets). This server plays them again.
Of their 748 steps 741 match completely: every answer, message and changed row.
The other 7 are duels of the first and the third case. There this server also
[names the opponent's gear](../../realm/online/parts/people/CONTRACT.md#sparring-and-arena), as still later versions do.

[Eleven trials](../../realm/online/trial/shared_numbers.py) change the table and the rows under a running server. They compare
every ambush of 40 roads for each of four chances with the dice, sign up below and at a raised level, and fight raids
against changed monsters, also with a change in the middle of a raid. In a fight with a monster and in one in the Arena the
values of a worn belt change while the server prepares the fight. Heroes put on each kind of gear with enough points and
with one too few. Sixty of them put plate on and take their points back in the same moment, and none may keep it.

[Eight more](../../realm/online/trial/shared_costs.py) change prices, the K-factor and the chances of a trip. Each price is
tried with one turn too few and with some to spare, also the lowest and the highest one. A room that is fought by hand and a
boss go on while their price changes. The finds of thirteen trips must be exactly those of their dice, up to the highest chances.

14 of the runtime faults below belong to the first trials and 20 to the others, and 12 of the proof faults to the
[rules](../../realm/online/shared/numbers/CONTRACT.md). In the laboratory above the numbers change while two servers play.

### Scenes on the road

An exploration or a journey can end with a scene that asks the player for a decision. The scenes, what a player has decided and
the effects of it are rows of [three more tables](../../realm/online/ROADS.md), which the original does not have. Without them,
without a right to them, or while both chances are 0, this server answers as before.

[Ten trials](../../realm/online/trial/scenes.py) make the tables and drop them again. They compare the scenes of 40 journeys and the
outcome of an option with unequal chances with the dice. A refused choice changes nothing, and six taps at the same moment buy an
option once. Effects count for one player and for nobody else, until they end. A scene that waits ends as soon as the player leaves
the zone by a journey, a teleport, a hearthstone or a knockout, and the way back does not bring it back. A scene that only a
newer server understands stays out. 15 of the runtime faults below belong to these trials.

### The endless dungeon

A later version of the TypeScript server has a dungeon whose floors get harder. It is the same for everybody for a week, with a choice of
three bonuses after each floor and a ranking. This server plays it by the [same rules](../../realm/online/parts/battle/CONTRACT.md#the-endless-dungeon),
and a run can go on at another server between two floors. Its three tables are not in the original's database, so the replay of the original's
recordings runs without them. Its monsters [announce their strong attacks](#announced-attacks) in every world.

In [the first case](../reference/later/README.md#what-the-dungeon-shows) that the later version recorded, one hero goes down 25 floors with a plan, one
fights by hand and one is too weak. In [the second one](../reference/later/README.md#what-the-dungeon-shows-with-nine-attributes) two heroes
have all nine attributes. This server repeats every roll, every find and every place in the ranking.

[Nineteen trials](../../realm/online/trial/dungeon.py) make the tables and drop them again. They play floors by the plan, by hand and through two
servers, leave, run away and lose, and compare the loot, the turns, the potions and the gear with what was there before. On five floors
they count what each monster drops. Of two
requests at the same moment one counts, and two players who reach a floor together find the same monsters. Whoever changes the plan in the
middle of a fight is paid like somebody who chose a move. A fight by hand keeps what the attributes gave at its start. The places of the
computer players are worked out a second time. 28 of the runtime faults below belong to these trials. The history can show the
dungeon's fights alone, so the message that lists its filters is longer than in the recording, which is a named difference.

### Bonuses of the raid sets

The original sells three sets of armour for raids and promises a bonus for two and for four pieces, but no code gives one.
This server gives them in raids, and since a later version the TypeScript server does too, by the same
[ten rules](../../realm/online/NUMBERS.md#bonuses-of-a-raid-set). Five percentages are rows of the table above.
The rules also change raids for everybody whose gear has health: the maximum health follows the gear of each room,
while in the original the one of the sign-up stays. One recorded walk shows this, as a named difference.

In the [recorded raid](../reference/later/README.md) of that later version four heroes wear raid sets. This server repeats every hit and heal of its log.

[Five trials](../../realm/online/trial/raid_sets.py) read what the shop promises and fight with other percentages, with half a set, with
broken gear and with gear that comes off or goes on during a raid. Health, mana, heals and the number of hits must be the ones that the rules give.
11 of the runtime faults below belong to these trials, and 2 of the proof faults to the [counting rules](../../realm/online/shared/sets/CONTRACT.md).
In the laboratory above two servers fight one raid in turns while the percentages change.

### Raids for one player

A later version also has raids that one player fights with hired companions, and this server has
[the same ones](../../realm/online/COMPANIONS.md). That version recorded
[five of them](../reference/later/README.md#what-the-raids-for-one-player-show), and this server repeats every answer and every row.

[Seven trials](../../realm/online/trial/companions.py) look at what no recording shows: a world without the two new tables, two equal
orders in the same moment, an order from a page that still shows an older raid, a raid that another server gives up during a round,
a connection that breaks at `COMMIT`, a companion whose row has gone, and the end of a season. 8 of the runtime faults below belong to them.
In the laboratory above two servers fight one raid in turns and get the same orders in the same moment.

### Announced attacks

In a later version of the original every monster of a camp, an ambush or a practice fight announces its strong attack. A combat
template can react to that, and each of its steps can choose whom to hit. This server fights by
[the same rules](../../realm/online/ANNOUNCED.md) as soon as it finds the two tables in which that version keeps these parts of a
template. The replay runs without them, so there it fights as the original does.

With the same tables a player can pick moves and targets round by round in a camp. One pick of their own costs the bonus that the
chest pays for a room won by the template alone. Automatic play then goes on with an open fight, where the original begins it anew.

In [the case](../reference/later/README.md#what-the-announced-attacks-show) that the later version recorded, four heroes fight in
camps, on trips, in practice, in duels, in three raids and against a world boss. This server repeats every roll of them.

[Six trials](../../realm/online/trial/announced.py) let the tables come under a running server and take one right to them away after
another. They save, change and refuse templates, and try a reaction at its threshold and one below. A counter has to cost a monster its
next move, and the target that somebody chose by hand goes before the one of the template.
[Seven more](../../realm/online/trial/by_hand.py) try what makes a fight one by hand and what its chest pays, the next move that the answer
names, potions without a step for them, the rest that automatic play does, and moves that are refused. 8 of the runtime
faults below belong to the first six trials and 14 to the others. None of the new rules has a proof.

### Attributes and the bonuses of gear

In the original a point of Vitality is worth more than any other, and Luck does nothing in a fight. A later version of the
TypeScript server has [14 more numbers](../../realm/online/NUMBERS.md#what-attributes-give) in the table for that, and three attributes that
the original does not know: Spirit, Speed and Perception. It also rolls [other bonuses](../../realm/online/GEAR.md) for gear. This server does both.
With the original's numbers a point gives what it gives there, so the replay needs no exception for attributes.
Eight more numbers say what two and three pieces of a [jewellery set](../../realm/online/NUMBERS.md#jewellery-sets) give. The original has no such sets,
and with its numbers they give nothing.
The bonuses have no such number. So the steps of the replay in which a piece gets one are named differences.

[Ten trials](../../realm/online/trial/attributes.py) change the numbers between two actions and work out what each of them must give then: for
health and rest, stamina and mana, the finds of a trip, gems and the workshop. Their heroes fight monsters on the road, in training and in
rooms, duel with others, and meet raids and two world bosses. The trials count critical and second hits, blows that glance and blows that miss.
A room that is fought by hand must keep the numbers of its start, and a raid those of each room's first round.
One hero wears two and three pieces of every jewellery set, and their bonus must count in fights, in the Arena, at a rock, at the forge and in the workshop.
30 of the runtime faults below belong to these trials, and 4 of the proof faults to
[a second hit and a glancing blow](../../realm/online/shared/stats/CONTRACT.md). The bonuses of gear have their trial with the next three.

### Five repairs

The original gives gear from hidden caches a rarity without its bonuses, and its raid shop sells nothing. A win over another
player in the Arena ends in an error and counts for nothing. The raid bestiary never counts a kill, and two friends can never spar.
Later versions repair all five, and this server does [the same](../../realm/online/REPAIRS.md). The replay runs without the rows of
the raid shop, so its list is empty there.
No recorded cache holds such gear. Two recordings have a win over another player. In `push-matches` the replay shows the
achievement and the notice, and `challenge-revenge-b-vs-a` shows only the saved answer. In `conquest` two members of a guild look at
the raid bestiary after a raid. All are named differences.

[Three trials](../../realm/online/trial/repairs.py) look at the caches and the shop. The first works out from the dice of 82 long trips
what they find and when, and which items with which bonuses their caches hold. It compares all of that with the answers and
the rows. In the second two players, one of them
in a season, buy all fifteen items. Names, prices and texts must be the ones that the original recorded, the bonuses those of
the rows. The third runs the start check. 16 of the runtime faults below belong to these three. Three more belong to the
Arena, two for the credit (`guild_credit` in [`people.py`](../../realm/online/trial/people.py)) and one for the notice
(`scout` in [`discord_desk.py`](../../realm/online/trial/discord_desk.py)). Two belong to the spar between two accounts (`duel_partners` in `people.py`).

### Explorations in one go

An exploration asks for nearly everything that it needs with its first two packets, is worked out in memory and saves each
changed row once. [The one that we count](../../realm/online/trial/STATEMENTS.md) sends 70 statements in 4 packets.
Before, it sent 90 and waited after almost every one. [These rules](../../realm/online/works/CONTRACT.md#packets-of-an-action)
say which statements may travel together and how long an answer may be remembered. Other actions wait less often than before,
but still for most of their statements.

No clause covers this layer, nor the sums that a trip keeps in memory. Trials do:

- [`packets`](../../realm/online/trial/check.py) sends random lists of statements to PostgreSQL, some with failures and some
  with long answers. Every list must say and store the same as its statements one by one.
- `packed` in the same file plays random actions that name questions ahead and leave changes waiting. They must hear and store
  the same as with a wait after each statement.
- [Random heroes](../../realm/online/trial/trips.py) of all levels explore, travel, fight and do what else touches the same
  rows, and each of them does it twice. The first time the server saves every fight and every cache of a trip before the next one
  begins, and asks for each remembered answer once more. The second time it works as always. Every answer, every live message and
  every row of the game's 87 tables must be the same, and so must the fights, cooldowns and loot in the server's own tables
  and the number of saved actions. Messages about who is online come by the clock and are left out. Another order of a list, of
  rows or of messages is no failure, but the trial prints where it saw one.
- [`lost`](../../realm/online/trial/world.py) cuts the connection with each packet of a trip in turn. Its turns, its fight,
  its log and its receipt must be saved once.
- A boss seldom wakes during a trip. So `found` in the same file makes long trips until a boss and an ordinary event have each
  woken between two fights of one trip. It compares their rows, the chat and the number of kills.

Of the runtime faults below 11 change the packets, and 11 change what a trip keeps in memory. Before
this release the same random heroes also compared this server with the released one before it: 102 worlds with 13,052 requests to
act, some of them refused, ended the same. That comparison used an earlier build of the same rules with all its proofs, and its
logs are unpublished.

One rule is new with this, for a shared world. PocketRealm's server takes only the guild when a member leaves or is removed, so
this can happen while an action of that member runs on the Rattle server. Then the old guild gets nothing for this member. The
action starts again if it took the tax of that guild, if it chose the member as the fighter of that guild in a round against a
boss, or if the guilds that it has locked are not the right ones any more. Bonuses of the guild that it has used already can stay.
The release before could still count the points and contracts of the member for the old guild, or count the ten points of a
round for nobody. Three trials play the other server with SQL: `removed` and `moved` in
[`settle.py`](../../realm/online/trial/settle.py), and `signup_kicked` in [`rounds.py`](../../realm/online/trial/rounds.py).
The last one runs on a server that is alone, where a signup can play the round. In a shared world the clock plays it, and the
guilds get their points in the same way.

### Trials and faults

52 [trial scripts](steps.py) run in 81 fresh databases.
The [first page trial](../../realm/online/trial/bootstrap.py) checks that reading a valid page leaves
87 public tables unchanged. It also checks that a stale site is cleared with one receipt,
that equipped items remain accessible beyond the 200 visible items and that resources and
monster families appear in order across 9 wild zones.
The 54 [core checks](../../realm/online/trial/check.py) race requests for the same player,
cut connections before, during and after commit and verify receipts and balances.

While one player waited for a lock, another completed 50 actions. The slowest took about 10 ms.
The trial counts each request to end a connection as a success without checking the result.
During 1,187 actions it reported that it ended 22 connections in five cuts. 1,187 of the actions
returned `200`, and the receipt count rose by the same number. 0 returned `503 BUSY`.
Each player finished with 1,000 turns minus one per success, plus zero to 30 turns.
When the database stayed unreachable, the server reported an unknown result after about 15 seconds.
The mixed game runs recorded 4 receipt probes after lost replies.
The totals include requests the clients abandoned. In those runs 40 players made 3081 requests (slowest 1.335 s), 200 players made 9949 requests (slowest 1.928 s).

The logs must contain 15 specific [recovery results](steps.py) across registration,
exploration, battle, guild settlement, mail and season transfers. The checks include a failed
transfer rolling back while another stays committed, and lost replies to the transfer and its final audit.
An optional step can fail on its own. The trials refuse a verification link, a kill announcement and
one automatic signup. They check the surviving writes, including recovery after a lost commit reply.

The [SQL trial](../../realm/online/trial/statements.py) counts the statements of 22 requests and the
waits for them, and the [hosting trial](near.py) those of full rosters and season transfers. The release requires exactly the
[published counts](../../realm/online/trial/STATEMENTS.md), on which the network times in the hosting instructions rest.

Ten clients share one address in the [load trial](../../realm/online/trial/measure.py).
Warm-up also counts against the request limit, so its timings cannot establish the speed of a successful read.
The trial-only spend route is exempt. The trials do not establish capacity limits.
Long lock waits, a costly character or a large ranking scan can still miss a deadline.

Of 39349 timed reads, 39349 hit the request limit.
All 9925 writes that began and ended in the timed phase returned 200. Their 95th percentile was 2.39 ms.
In the [scale trial](../../realm/online/trial/awards_scale.py) the first public ranking summary took 18.8 ms at 1,000, 65.6 ms at 5,000, 260.5 ms at 20,000
characters. With 20,000 permanent characters the slower of its two weekly jobs took 4.82 seconds. The
[flood trial](../../realm/online/trial/awards_flood.py) compares a weekly job running alone with one running
while one address keeps asking for rankings.
Closing a separate season of the size of the scale trial took 2 requests.
The trial delayed ranking inserts during the first request and restarted the server between requests.
Merging a season of 1,000 characters took 3 requests. The slowest took 6.02 seconds.
The trial held a lock on one player during the first request.
With 3,000 characters blocked by existing bets, the server transferred the remaining
50 in 0.608 seconds of merge requests. With only blocked characters left, the next
request waited for the expedition lock and ran 14 statements without transferring anyone.
In a separate [roulette trial](../../realm/online/trial/office.py), paying 3,000 winners
took 26 statements and 0.364 seconds. The trial checked balances, payouts and new achievements.

On `2e673563` the [earlier run](results/scale-sample.json) measured the public summary after a full weekly job.
It took 64.8 ms at 1,000, 657.6 ms at 5,000, 2,423.5 ms at 20,000 characters. Each time covers one read. The new page trial seeds five baselines instead, so
the times alone cannot show a speedup.

On `eccc3c82`, [two runs](results/storm-sample.json) used 40 players and seed 51.
The first failed with two `503 BUSY` expedition reads in 1,740 attempts. The repeat passed with
1,860 attempts. Each count includes 20 abandoned sends. Both runs detected all 10 deliberate SQL faults.
The refused reads took 3.045 and 3.449 seconds from request to close. A three-second lock timeout on a due
round could explain either delay.
Since `e8a8c4b7` the page shows the saved state if the wait times out
(`kept` in [`rounds.py`](../../realm/online/trial/rounds.py)).

Earlier [storm runs](../../realm/online/trial/STORM.md) on `e427410f` included two process kills per run.
An older build returned busy errors at 200 players. Repeating a seed does not repeat thread timing.

| Players | Seed | HTTP attempts | Slowest (s) |
| ---: | ---: | ---: | ---: |
| 40 | 51 | 2,340 | 2.230 |
| 200 | 201 | 9,248 | 5.576 |
| 200 | 202 | 9,048 | 5.914 |

The [checks](controls.py) in the [saved plan](results/baseline.json) require 143 edits to fail at the intended proof clause,
97 harmless edits to build and 320 runtime faults to be seen (8 by `announced.py`, 30 by `attributes.py`, 23 by `beside.py`, 14 by `by_hand.py`, 25 by `check.py`, 8 by `companions.py`, 7 by `discord_desk.py`, 4 by `discord_links.py`, 28 by `dungeon.py`, 13 by `faults.py`, 14 by `link.py`, 2 by `mail.py`, 6 by `payments.py`, 10 by `push.py`, 11 by `raid_sets.py`, 16 by `repairs.py`, 9 by `rounds.py`, 15 by `scenes.py`, 3 by `settle.py`, 20 by `shared_costs.py`, 14 by `shared_numbers.py`, 19 by `shared_world.py`, 10 by `storm.py`, 11 by `trips.py`).
The runtime faults change locks, receipt recovery, read order, queue
behaviour, visit times, letter delivery, payments, push messages and Discord notices.
They also change log lines, optional writes, skill choices, rewards, skill balances, ranking fallback,
the handling of broken expeditions, the rules for a shared world, the shared numbers and what attributes give.
The [settlement trial](../../realm/online/trial/settle.py) must detect a doubled treasury
reward, a level change logged before the contract that earned it, and points for a guild without its lock. The storm
faults change stored rows after a clean check and roll back. No trial exhausts all inputs or interleavings.

### What each method found

These faults were in earlier versions of the server. The first column gives our account of how we found them.
A review is an independent automated reading of the code.
In the browser we used the original website. For the comparison we replayed requests recorded on the original,
including those of the random players. Replay replaces generated IDs with their new values.
History means a reading of the original's older commits, see [an older world](#an-older-world).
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
| Browser | A hero whose stored talent had another name or price than the catalogue's could not learn another one. | `e3fe56b6` | `old_talents` in [`hero.py`](../../realm/online/trial/hero.py), suite `found-old` |
| Random players | A hero could not fight with a reward for 5,000 kills that had got bonuses. | `ac66d5c8` | [`gear.py`](../../realm/online/trial/gear.py), `arena` and `friendly_duels` in [`people.py`](../../realm/online/trial/people.py) |
| Random players | An enemy of the expeditions could not be fought by its ID. | `3927f355` | `spiderling` in [`battle.py`](../../realm/online/trial/battle.py) |
| Random players | The log of a room left out exhaustion and potions without healing. | `d9aa9a97` | Unit tests of the [battle part](../../realm/online/parts/battle/src/rounds.rt) |
| Random players | The attacker's Arena totals by skill omitted damage over time. | `3080382c` | [Tests][people] |
| Random players | Ambush logs said `Elite` whenever a message named an elite monster. The original says it only when the monster appears. | `109f2681` | Suites `found-roads` and `found-fights` |
| Random players | A spar failed when the friendship's account IDs matched players belonging to other accounts. | `6add538a` | `duel_partners` in [`people.py`](../../realm/online/trial/people.py), since a spar [goes by the accounts](#four-repairs) |
| Random players | An address that nobody can decode was refused before the session was asked for. | `8008ff5f`, `5f2bac51` | `check.py`, case `admission`, and suite `found-odd` |
| Random players | A fight plan with a place above 2,147,483,647 was refused before its other faults. | `e41a0c64` | Suite `found-odd` |
| Random players | Nodes that were found at the same moment came in another order. | `e40e0e4c` | Suite `found-trade` |
| History | A minor or plain stamina potion from before 21 June 2026 in the bag ended every fight whose plan drinks potions with `500`. In an expedition all three old ones gave today's amount. | `108d9712` | Suite `found-old`, `old_bottles` in [`battle.py`](../../realm/online/trial/battle.py), `preflight` in [`hosted.py`](../../realm/online/trial/hosted.py) |
| History | In a zone that a season had copied without tiers, a fight without a chosen monster ended with `500`. | `108d9712` | `season_tiers` in [`battle.py`](../../realm/online/trial/battle.py) |
| Review | Of two equal potions, one ordinary and one a season's copy, only one kind left the bag when a hero drank both. A walk could end with `500`. | `f7d206f2` | Suite `found-twins` |
| History | Players with equal crowns came in another order if their names differ in case or have an underscore. | `108d9712` | Suite `found-old` |

[office]: ../../realm/online/trial/office.py
[people]: ../../realm/online/parts/people/src/tests.rt

### Random steps

A walk can follow a fixed list or [choose moves by weight](../reference/README.md#random-walks) from a seed.
Earlier replies can affect later requests. We recorded 180 such walks with the original.
We replayed their 49,529 steps on `b67ee3ee`,
which has the repairs of all rows "Random players" above. 95 walks had no difference. In the other 85 walks 717 steps differed.

They showed one more fault: rooms and expeditions saved the wound of Death Mark with a kind of damage that the original
leaves out. `044428e2` repairs it. We attributed the other differences to behaviour described in the server contracts.
Our unpublished tally for the first 104 walks (26,279 steps) groups differing steps by reason.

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

Nine of the 180 walks are published as suites, recorded again. Eight have at least 300 steps.
One of them, `walk-odd-limits`, follows a fixed list and no
dice. We chose walks without a difference, so they do not show how often one differs. For the guilds we made 38 more
recordings of 150 steps each. Our separate tally shows three without a difference. The original repeats
one of these, `walk-guild-26`, our tenth published suite. In the other 35 we counted one to 15 differing steps
each for reasons of the same kinds. In three we also found the Death Mark fault.

Later repairs, answers with more fields and other [bonuses of gear](#attributes-and-the-bonuses-of-gear) gave seven of the ten suites
[named differences](differences.json): `walk-fights-1` in 46 steps, because every duel now names the gear of the opponent, and six
others in two to nine steps.

Four of the `found-*` suites keep short examples of faults from the walks. We saw each of them differ at the affected
steps on `a8626e42`, which lacks those repairs. `found-old` belongs to [an older world](#an-older-world) and `found-twins`
to a review. Five of its twelve steps differ on `b29753d7`.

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
after their end. Two officers who bought the same upgrade at once both paid for it. When an attacker beat another
player in the Arena, the original saved the match and returned an error.

We ran the Rattle build that evening before 23:11 UTC on 27 December. We did not record its commit.
The two fight repairs, `4122b713` and `a0e07c0e`, came on 28 December.

On 28 December the same twelve players spent 62 minutes on the first released program, `online` of `d5ff6c61`.
They sent 55,510 requests, and 5,699 of them changed something. We restarted the server twice, paused the database for ten
seconds and broke connections. Again we found nothing lost, no request that counted twice and nothing that the wrong player
got. During the pause two reading requests got `503 BUSY`. Another 33 requests got 500 when two heroes tried to spend
a point. Our script had given each all 160 attribute points at once. Later rewards brought two more, taking
spent and unspent points together above the allocation limit of 160. Nobody can earn more in normal play.

That evening they also spent 51 minutes on `online` of `dc0e2c4d`, before the service additions. With two restarts,
one pause and broken connections they sent 60,875 requests, and 5,411 of them changed something. We found no mismatch
and saw no status of 500 or above. Two pages of one player asked to renew the sign-in within 20 milliseconds. The first got a new token. The player had to sign in again.
We think the browser kept the old token. The original also allows only one renewal per refresh token
(`apps/api/src/services/authRouteService.ts`, lines 373 to 383). The token still works for access until it expires.

On 29 December they played for 52 minutes on `online` of `5ce763b9`. It has another SHA-256 than
the program of the trials. Payments, push messages and the [Discord bot](../../realm/online/bot/README.md) of the
same commit took part, with stand-ins for the payment processor, the push service and Discord. The browsers sent 61,306
requests, and 5,847 of them changed something. A second script acted for the same players. It bought Champion time
78 times, wrote 64 support tickets and sent 281 duel challenges in Discord. 155 of them were accepted in time.
We restarted the server twice and the bot once, paused the database and broke connections. We found nothing lost, no
request that counted twice and nothing that the wrong player got. Each accepted duel was decided once, each ticket had one
card in Discord and each notice one direct message. In one comparison six pages showed five to seven turns less than the
tables. A turn bank grows by one a second and the computer was busy, so we take this for the time between the two readings.

During the pause one request of the bot got `503 BUSY`. Another 14 requests got 500. For twelve tickets the cause was
our script, which had moved players to new account IDs while they were signed in. The other two showed a fault: the
script had stored a talent at another price than the catalogue's, and its hero could not learn a further one. The
original accepts such a talent. `e3fe56b6` repairs this.

The logs of these evenings are unpublished.

### Ten agents in one world

On 29 December ten AI agents shared one world for up to 48 minutes, on `online` and `discordbot` of `f86440ab`,
an earlier build of this version. Each had a browser of its own with the original's website and decided alone what to do.
A script had prepared their characters, a guild and an administrator. Between them they opened all 27 screen areas.
They cleared an expedition with five members, beat a world boss in five rounds, fought 28 Arena matches, placed 39
roulette bets, sent ten letters and 174 chat messages, used the bot's 14 commands, finished five Discord duels and
bought Champion time twice from the stand-in for the payment processor.

They wrote down 319 remarks. A further agent compared each with both source codes, the server's log and the tables. It
found no undocumented fault of the server or of the bot. Twelve requests got 500 for shop gear without an item
template, as on the original, before any payment. Three got 503 because outgoing letters were switched off. The treasury,
boss damage and rewards, Arena ratings, bets, letters and Discord notices agreed with the tables. Some turn debits and
raid drops could not be checked. Nobody saw an expedition fail, a finished guild contract, a change of season or the end
of Champion time. Their logs are unpublished too.

### An older world

A running world keeps rows that today's seed and code would no longer write. Six automated readers searched the
original's 2,710 commits for such rows and wrote down 27 findings. The original has no older players than those of
21 April 2026. Its design for seasons (`docs/superpowers/specs/2026-03-13-seasonal-architecture-design.md`, line 175)
says that the database is wiped and seeded anew, and the migration of that day fails if there are players.

So we seeded a database with the original's commit `0abd092b` of that day, applied all later migrations and compared the
seeded tables with those of a new world. Three things differ. The three stamina potions restore 30, 60 and 100 instead
of 75, 100 and 150. 27 leaders of monster families have the role `boss` instead of `mini_boss`. 250 more rewards of chests
belong to a family without naming a zone. Our server already took the last two. The potions needed a repair, and so did
two smaller things that the readers had found (`108d9712`). The suite `found-old` has the original's answers in such
a world. The version before the repair differs in 22 of its 27 steps.

The other findings were rows from before April, effects in a fight that is under way when the server changes,
differences that this report or a contract names, and records that only the original's Redis holds. The
[hosting guide](../../realm/online/HOSTING.md#update-move-or-return) says what a switch leaves behind there.

## What changes

We keep the [original quirks](../reference/FINDINGS.md) that extra gift fields buy only postage
and that some refusals save earlier work.
**A refresh token also works as an access token until it expires, 30 days by default, even after a rotation,
a logout, a change of the password or a password reset.** An open reset link stays valid for up to an hour
after a change of the address or the password. Both stay because the comparison needs the same answers.
If a token is stolen, restart every API process with a new `JWT_SECRET`. A process still using the old key accepts old tokens. See the
[account contract](../../realm/online/parts/entry/CONTRACT.md) before exposing this service.

On one server, overlapping automatic orders for the same player and site cost turns at most once. A later retry
after a lost reply can cost turns in the next room. Guild spending cannot exceed the treasury.
Saving a guild specialization now returns success.
The original could not encode the guild's `xp` in JSON. An attacker who beats another player in the Arena now gets
the saved result, and the win counts. The original tried to update a missing `pvpWins` field after saving the match.
Gear from hidden caches has its bonuses, the raid shop sells its items, the raid bestiary counts, and friends can spar
([five repairs](#five-repairs)).
Gear gets other bonuses with its rarity ([attributes and the bonuses of gear](#attributes-and-the-bonuses-of-gear)).
Some numbers can change while the game runs ([shared numbers](#shared-numbers)).
Jobs on one server run in sequence if they share a key, for example a player or a guild. Across servers writes rely on
database locks, and in a shared world also on the locks of the original in Redis.
Private PostgreSQL tables replace Redis for fights and pending loot. Refresh tokens stay in the public table.
A refused expedition order keeps its deadline. When a round falls due, a page request or the clock ends the run
as failed if the room or its monster list is missing, or the theme is missing or unknown. Later orders see an inactive run.
With an unknown theme the original can still finish with the stored enemies, but a defeat that would reopen
recruitment gives `NO_THEMES`.

### Named replay differences

An [earlier run](results/observations.json) of 71 suites on `a04b8f78` had only differences listed
at the time, before the service suites. In the default order the [current](differences.json) list has 2317 fields at 214
steps, and 7 more for the [later versions](#shared-numbers). The earlier run had 1027 at 82, with `casino` (stored bets) and `seasons` (season tie) in the other order.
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
| `admin` | `admin-items-grant-gear` | Both rare boots get two other bonuses. `inventoryAdded` is compared in the order of its values, so the pieces change places there. |
| `baglimits` | `mine-node-race` | Both miners act in sequence after the last potion. Two yields and two payments persist. |
| `baglimits` | `use-hp-race` | The second potion heals four HP and removes the final dose. |
| `baglimits` | `repair-item-race` | The second repair sees full durability and has no cost. |
| `boss` | `boss-get-triggers-round-resolution` | World defeat and personal badges pass the two zone announcements during membership checks. Pairing by message position rotates the same chat IDs. |
| `bossfall` | `finish-wolf-1-resolve` | World defeat and personal badges pass the two zone announcements during membership checks. Pairing by message position rotates the same chat IDs. |
| `brews` | `forge-1` | The upgrade of the sword adds more critical damage, and `addedBonusStats` names it. |
| `casino` | `roulette-round-after-bets` | The round lists the same two wagers in the order in which they were stored. If AmberOak's came first, nothing differs. Both amounts and all subsequent bets match. |
| `casino` | `race-roulette-bets` | Two simultaneous bets, 100 gold on red by AmberOak and 100 on black by BirchLeaf, can commit in either order. Everybody sees both, and the first badge of the first player arrives before the second bet. |
| `closed` | `resolution-busy` | No Redis resolver lock blocks settlement. First request spins 28 and sends the result. |
| `closed` | `settle` | Spin 28 already paid, skipping the later spin of 33, its payouts and event. |
| `closed` | `show-result` | The display retains spin 28. |
| `closed` | `results` | The history retains spin 28. |
| `closed` | `bet-busy` | The late bet sees betting closed after settlement. |
| `closed` | `bad-loot` | The malformed Redis session has no corresponding stored loot. |
| `closed` | `bad-loot-restored` | The repeated claim still sees no session. |
| `conquest` | `bestiary-a`, `bestiary-b` | Counts the monsters that the guild has defeated in its raid. The original saves every kill, but its page looks for each under another name and shows none. |
| `conquest` | `tokens-a`, `tokens-b` | The database of the recording has no rows of the fifteen items, so the list is empty. The original offers them, although nobody can buy one. |
| `contention` | `competing-turns` | Three serialized exchanges spend 10, 11 and 12 turns in that order. Only the two intermediate replies change. Final gold and turns agree. |
| `contracts` | `defend-arena` | The answer also names what the defender wears. The recorded version has no such field. |
| `contracts` | `craft-for-rarity-1` | The original takes two more draws for each sword that is better than a common one. So from the second of them on the swords of this batch have other rarities and bonuses. |
| `craftlimits` | `salvage-batch-race` | The first caller salvages the batch. The other finds no eligible items. |
| `craftlimits` | `salvage-race` | The first caller salvages the item. The other sees a missing item. |
| `craftlimits` | `forge-reroll-sacrifice-race` | The second reroll sees the consumed sacrifice missing. The first one gives critical damage in place of accuracy, by the rule in GEAR.md. |
| `craftlimits` | `forge-upgrade-sacrifice-race` | The second upgrade sees the consumed sacrifice missing. |
| `discord-report-fields` | `min`, `repeat` | The reported screen contains only a space. After trimming it, the webhook uses `unknown` to keep the Screen field nonempty. |
| `expedition` | `expedition-no-room-auto` | A refused auto-resolve keeps the deadline so the clock can end a broken run. The original clears it before reporting NO_ROOM. |
| `expedition` | `expedition-shop-list` | The database of the recording has no rows of the fifteen items, so the list is empty. The original offers them, although nobody can buy one. |
| `expedition` | `expedition-shop-purchase-success` | The recording makes a row for this one item. The bonuses are in the row, and the bought item has none of its own. This row names two that no worn item counts. |
| `finale` | `season-arena` | The answer also names what the defender wears. The recorded version has no such field. |
| `found-fights` | `empty` | The accounts of these two players are no friends, so the turns no longer matter. |
| `found-fights` | `spar` | The accounts of these two players are no friends. Nobody fights, pays or gets a letter. |
| `found-odd` | `too-large` | A fight plan with a place above 2147483647 is refused before anything is written. The original fails at the database. |
| `found-odd` | `change` | The same place in a change of the plan. |
| `friends` | `friends-block-c-blocks-a` | Blocking removes the single pending request, leaving no reverse row to delete. |
| `friends` | `friends-request-mutual-race` | Only one direction is pending. The second sender sees ALREADY_PENDING. |
| `friends` | `friends-mail-inbox-b` | The letter of the spar is in the mailbox too. Both letters have the same time in the laboratory, and this one was saved first. |
| `friends` | `friends-mail-unread-count-after-read-b` | The letter of the spar is still unread. |
| `friends` | `friends-mail-unread-count-b` | The letter of the spar is unread too. |
| `friends` | `friends-spar-recovering-refusal` | The original does not find the friendship. Here the attacker's recovery refuses the spar. |
| `friends` | `friends-spar-insufficient-turns-refusal` | The original does not find the friendship. Here the empty turn bank refuses the spar. |
| `friends` | `friends-spar-distinct-account-and-player-ids` | The original does not find the friendship. Here the two friends fight. The spar costs 200 turns, initializes the skills of both and sends a letter. |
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
| `later-attributes` | `challenge`, `revenge`, `mage`, `spar` | The answer also names what the defender wears. The recorded version has no such field. |
| `later-costs` | `spar`, `challenge`, `revenge` | The answer also names what the defender wears. The recorded version has no such field. |
| `outside` | `link`, `link-again` | A code no bot issued gets an invalid-code reply instead of a missing-key error. |
| `push-arena` | `challenge-unnoticed` | The answer also names what the defender wears. The recorded version has no such field. |
| `push-arena` | `challenge` | The zone membership check drops the Gladiator chat line for former listeners. The browser notification agrees. The answer also names what the defender wears. |
| `push-boss` | `defeat` | Player d has left the zone and receives only the world announcement. Four zone lines are missing. For current listeners the zone check changes delivery order and the matching of chat IDs. |
| `push-catchup` | `list` | The zone check delays Boss Hunter chat. The defeat message and private notices can arrive first, changing the matching of chat IDs. |
| `push-delivery` | `survivors` | After the 404 and 410 removals the ten-device limit admits two more endpoints and leaves five of the 15 survivors out. |
| `push-delivery` | `mixed` | All 17 subscriptions have the same time. The ten selected endpoints include both devices that return 404 and 410. |
| `push-expired` | `defeat` | Player d has left the zone and receives only the world announcement. Two zone lines are missing. For current listeners the zone check changes delivery order and the matching of chat IDs. |
| `push-expired` | `attack` | The zone membership check drops the Gladiator chat line for former listeners. The browser notification agrees. The answer also names what the defender wears. |
| `push-launch` | `no-room` | The refused order leaves next_round_at intact. The original clears it before answering NO_ROOM. |
| `push-matches` | `beat-bot` | The achievement has come with the victory before. The answer also names what the defender wears. |
| `push-matches` | `draw`, `revenge` | The answer also names what the defender wears. The recorded version has no such field. |
| `push-matches` | `winner` | The original saved the win and then failed. The server returns the saved match, counts the win and sends the defender's notice. The cooldown agrees. The answer also names what the defender wears. |
| `push-pvp` | `challenge-exact` | The zone membership check drops the Gladiator chat line for former listeners. The browser notification agrees. The answer also names what the defender wears. |
| `push-rounds` | `auto` | With no enemies left alive the last room ends without playing a round, adding a summary or allocating skill points. |
| `push-spawn` | `ordinary-mob` | The server rejects a Field Mouse as a boss. It creates no event, encounter or audit row and sends no push. |
| `push-wipe` | `wipe` | World chat announces the wipe before the Humbling Experience zone line. The order also changes the matching of chat IDs. |
| `pvp` | `challenge-revenge-b-vs-a` | A saved victory returns 200. The answer also names what the defender wears. |
| `pvp` | `notif-read-all-c` | Both images of the acknowledged match retain the updated starting rating. |
| `pvp` | `challenge-a-vs-b`, `challenge-admin-d-vs-b-1`, `challenge-admin-d-vs-b-2` | The answer also names what the defender wears. The recorded version has no such field. |
| `pvp` | `race-challenge-c` | The second match sees rating 1015. Both wins count. Three former zone members miss the Gladiator message. The answer also names what the defender wears. |
| `questing` | `defend-arena-1`, `defend-arena-2` | The answer also names what the defender wears. The recorded version has no such field. |
| `questing` | `craft-swords-1` | The original takes two more draws for each sword that is better than a common one. So from the second of them on the swords of this batch have other rarities and bonuses. |
| `questing` | `craft-swords-2` | The original takes two more draws for each sword that is better than a common one. So from the second of them on the swords of this batch have other rarities and bonuses. None of them is rare now, so there is no badge, no announcement and no progress in the quest for good work. |
| `questing` | `craft-swords-3` | The original takes two more draws for each sword that is better than a common one. So from the second of them on the swords of this batch have other rarities and bonuses. One is rare, the first one of this player. So the badge and the announcement come here and not one batch earlier. |
| `questing` | `craft-swords-4` | The original takes two more draws for each sword that is better than a common one. So from the second of them on the swords of this batch have other rarities and bonuses. They bring the quest for good work to three of four. |
| `quests` | `quests-list-b`, `quests-list-init`, `quests-list-repeat`, `reroll-daily` | Daily quests use consecutive milliseconds to keep their draw order. The reference clock gives all three the same time. |
| `ranks` | `auto` | Each enemy that the missed blow jumps to has its ID, in the answer and in the saved history. |
| `ranks` | `miss` | Each enemy that the missed blow jumps to has its ID. |
| `rechecks` | `abandon-in-progress` | Resolution holds the actor through settlement. Abandonment cannot interrupt the second read. |
| `recovery` | `repair-outfit-twice` | After the extra rest one repair spends fifty turns. The second finds no damage. |
| `recovery` | `recover-twice` | Only the first queued request recovers. The other sees NOT_RECOVERING. |
| `recovery` | `resolve-twice` | The first seed clears the room. The second sees the site already deleted. |
| `recovery` | `rest-twice` | The second rest spends ten more turns and heals twenty more HP. |
| `rooms` | `concurrent-round-3` | Holding the bank lets the third round settle and grant loot. |
| `rooms` | `concurrent-check` | The check sees one more XP and no active site after settlement. |
| `seasons` | `admin-seasons-merge-1`, `auth-season-archives-a` | All 17 tied categories were archived at season end. B is first, A second, including A's account view. The recording had no cached ranks. |
| `spar` | `contended-spar` | The locked bank allows the spar, initializes skills and spends 200 turns. The answer also names what the defender wears. |
| `spar` | `fight` | The next fight inherits initialized skills and 200 fewer turns. The answer also names what the defender wears. |
| `tavern` | `discover-neighbors` | The actor receives the exploration achievement before the discovery message. NPC responses are unchanged. |
| `versions` | `pvp-challenge-a-vs-b` | BirchLeaf already announced Dedicated after the contested craft. The same achievement cooldown suppresses both Gladiator chat rows. The answer also names what the defender wears. |
| `versions` | `admin-admin-turns-grant`, `boss-boss-signup-concurrent-ab`, `casino-exchange-success-a`, `combat-auto-resolve-room-1`, `combat-start-melee-victory`, `crafting-craft-no-turns`, `crafting-salvage-batch-no-turns`, `crafting-salvage-no-turns-retry-2`, `expedition-expedition-recover-ko-success-retry-2`, `expedition-expedition-signup-2-b-retry-3`, `forage-hp-recover-success-retry-3`, `forage-hp-rest-success`, `forage-mine-partial`, `forage-resources-rest-stamina-retry-2`, `guild-guild-create-a`, `guild-guild-project-turns-player-a`, `inventory-repair-damaged-retry-2`, `inventory-repair-equipped-damaged`, `player-skillpoints-respec-success-retry-2`, `pvp-scout-b`, `quests-ach-claim-turns-retry-2`, `travel-explore` | The bank lock lets the action finish while other clients write. The original ran out of retries. |
| `versions` | `travel-wild-travel` | The bank lock lets the action finish while other clients write. The original ran out of retries. Since `109f2681` the ambush log in `events` and `activity_logs` names the monster without its role. Since `29edbda6` the comparison sorts the new items in `stateUpdates`. |
| `versions` | `pvp-challenge-a-vs-b-retry-2` | The bank lock lets the action finish while other clients write. The original ran out of retries. The answer also names what the defender wears. |
| `versions` | `crafting-forge-reroll-no-turns-retry-3` | The bank lock lets the action finish while other clients write. The original ran out of retries. The bonus follows the rule in GEAR.md. |
| `versions` | `crafting-forge-upgrade-no-turns-retry-3` | The bank lock lets the action finish while other clients write. The original ran out of retries. The two unchanged sacrifice identities appear in reversed deletion order in this run. |
| `versions` | `crafting-forge-reroll-no-turns` | The reroll gives the sword a smaller critical chance. |
| `versions` | `crafting-forge-upgrade-no-turns-retry-2` | The upgrade of the sword adds more critical damage, and `addedBonusStats` names it. |
| `walk-crowd-5` | `66-unread-count` | The letter of the first spar is unread. |
| `walk-crowd-5` | `104-spar` | The original does not find the friendship. Here the two friends fight a second time. |
| `walk-crowd-5` | `37-spar` | The original does not find the friendship. Here the two friends fight. |
| `walk-crowd-9` | `297-inbox` | The letter of the first spar is in the mailbox too. Both letters have the same time in the laboratory, and this one was saved first. |
| `walk-crowd-9` | `23-spar`, `56-spar` | The original does not find the friendship. Here the two friends fight. |
| `walk-crowd-9` | `39-exchange`, `124-exchange`, `151-exchange` | This player has paid 200 turns for a spar. |
| `walk-fights-1` | `17-challenge`, `18-challenge`, `24-challenge`, `27-challenge`, `33-challenge`, `45-spar`, `48-spar`, `59-challenge`, `61-spar`, `70-spar`, `71-spar`, `74-challenge`, `79-spar`, `80-spar`, `88-spar`, `89-spar`, `100-challenge`, `101-spar`, `104-challenge`, `121-spar`, `124-spar`, `137-spar`, `142-challenge`, `146-challenge`, `167-challenge`, `173-challenge`, `174-challenge`, `180-challenge`, `183-spar`, `191-spar`, `194-challenge`, `211-spar`, `231-spar`, `236-spar`, `241-challenge`, `246-challenge`, `253-spar`, `266-challenge`, `267-spar`, `272-spar`, `281-challenge`, `284-spar`, `286-spar`, `291-challenge`, `297-challenge`, `300-spar` | The answer also names what the defender wears. The recorded version has no such field. |
| `walk-fights-5` | `98-auto-resolve`, `144-auto-resolve` | Each enemy that the missed blow jumps to has its ID, in the answer and in the saved history. |
| `walk-fights-5` | `74-pending`, `205-pending` | The legendary dagger that waits has all four bonuses of its slot. In the original critical damage came twice, and the critical chance was missing. |
| `walk-fights-5` | `297-fight` | The uncommon dagger of the monster has accuracy in place of Luck. |
| `walk-fights-5` | `4-fight`, `12-fight`, `183-track` | The uncommon dagger of the monster has critical damage in place of accuracy. |
| `walk-fights-5` | `256-discard` | This is the dagger of step 12 with its critical damage. |
| `walk-guild-26` | `85-sweep`, `98-abandon` | After the sign-up a member put on gear with less health, so there are 20 points more than the maximum. In the original Regeneration takes them away and counts as -20. Here nobody begins a round with more. |
| `walk-guild-26` | `74-smith` | Both uncommon robes have other bonuses. `inventoryAdded` is compared in the order of its values, so the pieces change places there. |
| `walk-guild-26` | `58-forge` | The reroll gives the vest dodge in place of Luck. |
| `walk-guild-26` | `38-smith` | The uncommon greaves have dodge in place of health. |
| `walk-guild-26` | `37-forge` | The upgrade gives the belt space in place of Luck, and `addedBonusStats` names it. |
| `walk-odd-6` | `311-type-2` | The answer also names what the defender wears. The recorded version has no such field. |
| `walk-odd-6` | `151-sensible` | The database of the recording has no rows of the fifteen items, so the list is empty. The original offers them, although nobody can buy one. |
| `walk-odd-6` | `387-source-padded` | The history can also show the fights in the endless dungeon alone, so the list of its filters has one entry more. |
| `walk-trade-2` | `107-grant` | All three rare blades get other bonuses. `inventoryAdded` is compared in the order of its values, so the pieces change places there. |
| `walk-trade-2` | `6-outfits`, `230-expedition-shop`, `278-expedition-shop` | The database of the recording has no rows of the fifteen items, so the list is empty. The original offers them, although nobody can buy one. |
| `walk-trade-2` | `138-craft` | The third staff has magic power in place of accuracy. |
| `walk-trade-2` | `100-craft` | The uncommon staff has accuracy in place of Luck. |
| `walk-trade-2` | `284-upgrade` | The upgrade gives the dagger critical damage in place of accuracy, and `addedBonusStats` names it. |

### Limits outside those observations

Automated readers compared the first version at `0372c6b1` with 2,402 unit tests of the original and found
[54 more differences](../original_tests/README.md). The first assessment was that
30 of them are better in the original. A player can meet 15 of the 54 in normal play on that first version.
Six of those 15 have since been repaired.
The [33 repairs](../original_tests/README.md#repaired-since-the-first-version) cover 32 entries and
include continuing a manual room fight after round 1,000 while both sides live. The original tests have
not been run against this server. The repair list names the server trials that cover each change.

In a separate [browser test](results/website-sample.json), the unchanged website passed the same
87 steps and 80 checks of prices, rewards and balances on both servers.
That run used an earlier build without proofs. The release script does not run the browser.

- The earlier browser build lacked the administrator purchase lookup. With payments enabled,
  an administrator can now read a character's purchases.
- An ordinary GET to an unknown `/api/v1/admin` path returns 404 before the role check. The original
  checks access first and returned 403 for a signed-in player without the role.
- After `session:revoked`, the WebSocket closes with code 1000. The original sent no code.
- A [kept ranking](../../realm/online/parts/awards/CONTRACT.md) normally refreshes on the first request after
  60 seconds. The viewer's own rank can be newer, so the website can mark a neighbour's row as the player's own.
  If the read fails, the server can show an older public page with its original time and no private rank.
  The [trial of kept pages](../../realm/online/trial/awards_kept.py) covers their age and that a payout, the end of a
  season, the evaluation of its rewards and its merge drop them.
- The [equipment page](../../realm/online/parts/goods/CONTRACT.md) and repairs of equipped items use physical row
  order. The original specifies no order. Updating a slot can move it. Equip and unequip replies list slots alphabetically.

The [guild grant and upgrade race](../../realm/online/parts/hall/CONTRACT.md) can also finish in
the opposite order. The list names both for `guild-admin-treasury-vs-upgrade-race`.
The [world clock](../../realm/online/parts/world/CONTRACT.md) survives restarts. Exploration can
skip a discovery when the clock is busy. [Season closure](../../realm/online/parts/office/CONTRACT.md)
can take several requests. Each character transfer commits separately. A failed transfer can be
retried. Fresh public rankings show the remaining characters. Archives use the standings saved for each category.
For older seasons evaluation or merge can fill in missing standings.

There is no compression. Invalid UTF-8 and unpaired escapes can be rejected.
Guild search treats `%` and `_` literally. Combat history treats them as wildcards.
Withdrawal results are restricted to the owner. Host edits cannot raise character XP above one billion or spent
and unspent attribute points above 160 in total. Later rewards can still put the hero over the point limit.
More than 160 points in Vitality alone prevent loading, rest and travel.
The database check reports negative prices for recipes and journeys. A boss round admits at most 64 fighters.
Ordinary enemies need a catalogue match. Expedition enemies use their stored statistics.
Training requires positive health and a defence scroll can affect magic defence too.
Pre-epoch season dates are unsupported. Some process gauges read zero. A crash can lose queued
mail or latency samples. None of these limits permits an extra replay difference.

Without the payment key, valid checkout and confirmation requests for an existing player report
`STRIPE_NOT_CONFIGURED`. Without push settings subscriptions stay local. Without `DISCORD_INTERNAL_API_KEY` the bot
routes stay hidden. If `DISCORD_LINK_CODE_SECRET` is also absent, a signed-in claim with a well-formed code returns
`DISCORD_LINK_CODE_INVALID`. The original reports a missing secret. Without `RESEND_API_KEY`, `forgot-password`
and `resend-verification` report that email is unavailable. A reset link still works until used, replaced or expired.
The [sender trial](../../realm/online/mail/CONTRACT.md) uses a local stand-in and calls no real mail service.

## Third-party code

The [Open Rattle packages](../../realm/foreign/openrattle/README.md) at revision `f9cd6f89d1423695806cc7320c71807d98fb471c`
come with the [Apache 2.0 licence](../../realm/foreign/openrattle/LICENSE) and
[notice](../../realm/foreign/openrattle/NOTICE). Two independent automated reviews of the 77 files
reported no backdoor. The Redis client came later and had two reviewers of its own. No person read every line. The reviews
and the logs of the first isolated runs are unpublished. In a watched run the trials of the Redis client used no address
outside the loopback.
The release check compares the source and build file hashes, recorded external operations and direct dependencies.
The foreign libraries disable their own build-time proofs. Their correctness and safety remain unproved.

| File under `realm/online` | Package | Use |
|---|---|---|
| [`base/src/lib.rt`](../../realm/online/base/src/lib.rt) | `postgres` | Database sessions, queries and certificate roots |
| [`base/src/line.rt`](../../realm/online/base/src/line.rt) | `postgres` | Answers that came ahead |
| [`base/trials/src/main.rt`](../../realm/online/base/trials/src/main.rt) | `postgres` | Trial of statements that travel together |
| [`app/src/entry.rt`](../../realm/online/app/src/entry.rt) | `crypto` | Compare the supplied bot key by digest |
| [`app/src/settings.rt`](../../realm/online/app/src/settings.rt) | `crypto` | Digest of the configured bot key |
| [`app/src/payments.rt`](../../realm/online/app/src/payments.rt) | `crypto` | Random checkout idempotency keys |
| [`https/src/lib.rt`](../../realm/online/https/src/lib.rt) | `tls`, `x509` | Encrypted delivery and server certificate checks |
| [`link/src/socket.rt`](../../realm/online/link/src/socket.rt) | `redis`, `tls`, `x509` | Commands and answers of Redis, encrypted, with certificate checks |
| [`link/src/link.rt`](../../realm/online/link/src/link.rt) | `crypto` | Random texts for locks of a shared world |
| [`parts/discord/member/src/links.rt`](../../realm/online/parts/discord/member/src/links.rt) | `crypto` | Random link codes and keyed digests |
| [`parts/discord/src/tickets.rt`](../../realm/online/parts/discord/src/tickets.rt) | `crypto` | Random public ticket IDs |
| [`push/src/browser.rt`](../../realm/online/push/src/browser.rt) | `crypto` | Browser message encryption and signing |
| [`shared/champion/src/lib.rt`](../../realm/online/shared/champion/src/lib.rt) | `crypto` | Payment signature comparison |
| [`bot/gate/src/gateway.rt`](../../realm/online/bot/gate/src/gateway.rt) | `tls` | Validate the gateway host name during discovery |
| [`bot/gate/src/socket.rt`](../../realm/online/bot/gate/src/socket.rt) | `crypto`, `tls` | Secure gateway connection and random frame masks |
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

The second command checks the sources before replay. To select replay alone use `bash scripts/verify-server.sh replay`.

```sh
bash scripts/verify-server.sh
bash scripts/verify-server.sh sources replay
bash scripts/verify-server.sh bot
```

The last command selects only `bot`. It still runs the shared build and tests before both bot comparisons,
including the pair. The complete sequence is
`sources prove compare trials replay bot faults records`. `SERVER_JOBS` sets how many build steps
run at a time, three by default. Set `SERVER_WORK` to an existing folder outside `/mnt` to keep the Bazel cache
in its subfolder `pocketrealm-verify`. Each requested step runs again. Only one run at a time can use the folder.
The script marks this subfolder with the file `made-by-verify-server` and refuses a link or files without that mark.
Build dependencies are fetched before isolation. Builds and trials use private loopback without the host home.
Replay uses containers. Source checks and publication run on the host.
Each replay gets a fresh server, including draining and degraded.
`sources` also runs the tests of the comparison and of this check and looks at the generated files.
Each run of the first 7 steps has a numbered log under `ordered/server`, grouped by input digest.
Logging starts after preparation, so a failed download before the build leaves no log.
`records` checks that the latest runs of all 7 steps passed with the same inputs.
After the baseline and historical checks pass it writes the step records, [baseline](results/baseline.json),
this report and the README label. It has no numbered log of its own.
Use `python3 -B online/server/check.py` to check a published release. For a draft add `--draft`. The same
baseline and historical checks apply. Changing a quoted sentence changes the digest of the difference list in the baseline.
The historical record keeps the digest of its own run, and the check refuses any change to that record.
