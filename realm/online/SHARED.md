# One world, several servers

These are the rules for every game server that shares one PostgreSQL database and one Redis with others.
Most of them come from the original TypeScript server, which was written to run as several processes. The page says where it does less.
The Rattle server follows them, and so can any later version of the game that wants to join.
Some numbers of the game are rows in the same database, so that every server plays with the same ones. They have [a page of their own](NUMBERS.md),
and so have the [scenes on the road](ROADS.md), the [announced attacks](ANNOUNCED.md) of monsters with what combat templates do about them,
and the [bonuses that gear gets with its rarity](GEAR.md).
Another page describes [five repairs](REPAIRS.md) that all servers of a world should have, and one more the
[raids for one player](COMPANIONS.md).

"Server" always means a program behind one website. A "site" is a place with monsters inside the game.
"The original" is PocketRealm at commit `49b2bb4e`, and the links with this name lead to its code.

## What players may expect

These are the rules servers should keep. An original can break them even on its own, especially
[when two requests meet](#when-two-requests-meet) or [a server stops](HOSTING.md#after-a-stop-or-a-restore).

1. An account works on every website. Saved changes are shared, though [cached copies](#what-others-keep-in-redis) can lag behind.
2. Protect gold, items, turns and experience from loss, duplication or double spending even when a player acts on two websites in the same second.
3. The casino has one wheel. Pay each accepted bet exactly once, wherever it was placed and whoever draws the number.
4. A boss fights one round when it is due, with everybody who signed up anywhere, and keeps the damage of every round.
5. A guild raid moves on once for each due round.
6. Members of a room hear its messages on all websites. A post already on its way can arrive after a change of room.
7. An API logout that deletes a valid stored refresh token asks every website to disconnect that character. A password change or reset does the same for the whole account. The original website's Logout button just clears the browser's own tokens.
8. Weekly crowns are given once. World events and bosses keep to their limits.
9. A surviving Rattle server scans for due rounds. A dead server's round lock lasts up to 30 seconds. An idle original may have no timer for a boss or raid started elsewhere until somebody visits or the original restarts. Weekly crowns have a 15-minute wait before takeover.
10. While Redis is away the Rattle server waits to draw, play boss rounds and start awarding crowns. It looks back one day for undrawn rounds with bets. An original gives up on Redis after about 26 seconds ([original][redis]) and has to be restarted first. A chat message can end it even earlier, see [the hosting instructions](HOSTING.md#several-servers-for-one-world).

[What stays on one website](#what-stays-on-one-website) has the exceptions in detail.

## The database decides

Redis tells the servers who does something. PostgreSQL makes sure that it happens only once. Every change must be safe
even if a lock in Redis has run out.

| What | Rule |
| --- | --- |
| Any change | One transaction. Either lock the row before reading it, or name the value that was read in the `WHERE` of the update. Never write back a number that was read without a lock |
| Gold and counters | `SET gold = gold + $1`, never an absolute value |
| Turn bank | Lock `turn_banks`, or compare its three old values ([original][bank]). A spend or refund keeps a later bank time up to one second ahead of Rattle's clock |
| Boss round | Update only `WHERE round_number = OLD AND status = 'in_progress'` ([original][boss-guard]) |
| Raid round | Update only `WHERE round_number = OLD AND status = 'in_progress' AND next_round_at IS NOT NULL` ([original][raid]). Auto-Resolve can proceed without the deadline |
| Raid for one player | Lock the player, and update only `WHERE attempt = OLD AND current_room = OLD AND round_number = OLD AND status = 'in_progress'`. [Its own page](COMPANIONS.md) has the rules |
| Wheel | Set the result only `WHERE result IS NULL`, in the same transaction as the payouts |
| Crowns | The key of player, category, week and realm is unique. Insert with `ON CONFLICT DO NOTHING`, and only if this category has no crowns yet for the week and the realm |
| World event | Check the limits and insert in one `SERIALIZABLE` transaction ([original][event]). A failure with `40001` means that somebody else was first |
| Discord notice | `dedup_key` is unique |
| Choice in a [scene](ROADS.md) | Save it only `WHERE choice IS NULL` or under the lock of the player, in the same transaction as everything that it brings |

Each raid room begins at round 0. For half a second between rooms Rattle saves the last round number plus one
and clears the deadline. During that pause the original cannot claim the old room or save a forced round. Rattle restores
round 0 and the deadline saved as `rattleDeadline` in the room snapshot. After a stop keep a shared Rattle server
running so the next clock, page or order that locks the run can finish opening the room. An original that takes
longer than half a second to claim the old room can still take the new one by mistake.

## When two requests meet

The original sometimes reads a balance or a limit without locking the row and writes later using the old value.
Two requests in that gap can spend or earn twice, even on one original alone. Rattle locks first, but a lock
cannot make the original repeat a check it has already made. Wait for one action to finish before starting another
that uses the same items, money or allowance.

| Actions on the original | What can happen |
| --- | --- |
| Sell, split, stash or add to a stack | The same pieces can be sold or moved twice, or a new addition can disappear. |
| Claim quests or buy in the quest shop | One quest can pay twice. Two purchases can exceed the limit or leave a negative token balance. |
| Open the weekly guild contracts or reroll daily quests | Two sets of three contracts can appear, or two different quests can use the same daily reroll. |
| Claim a daily bonus across midnight | A late claim can pay yesterday's bonus again in place of today's. Finish the claim before opening the new board. |
| Bet or spend gold | Two bets can use the last gold or exceed the round limit. Even postage can leave a negative balance if the original deducts a loss from a fight afterwards. |
| Challenge in the Arena | A second paid fight can ignore the wait and overwrite the first change of rating. |
| Launch a raid or change guild specialization | Two raids can recruit on one budget. The same change of path can cost twice. Either can overdraw the treasury. |
| Earn guild experience or pay guild tax | An original saving a total after crafting or a boss round can erase another award, even a raid's increment. Two tax payments can exceed the treasury cap. |
| Use a reset scroll, pay for a reset or assign points | A second reset can cost turns for an empty tree. Assigning points can erase a badge or level grant. |
| Forge or repair | Two orders that swap the target and sacrifice can cost both pieces and both fees. Wait for combat wear to settle or it can undo a paid repair. |
| Fight, gather or rest | One last potion can help two fights, one scroll can boost two harvests and two rests can charge for one refill of stamina or mana. |
| Ask for a friendship | Two players who ask each other in the same moment both succeed, and each then sees the other twice. Declining one of the two requests repairs it. |
| Claim a starter weapon, buy raid gear or send mail | Two claims can give two weapons. Two purchases can put the bag over capacity. The inbox can stay over its limit until another delivery. |

An original working from an old list of due bosses can play two rounds back to back and charge the next
automatic signup early. Join raids well before recruitment ends. A late member can pay for a raid that failed
on the earlier head count. Let one officer give orders, one at a time. Two automatic plays can both record
bestiary kills. A late start or wipe can reopen a failed raid and a late abandonment can erase a victory.
Forcing a round while an original saves it can lose a knockout or count a potion twice.

### PocketRealm's newer server

On these pages "the original" is the game at `49b2bb4e`. Since [`ea843a74`](https://github.com/Clar17y/PocketRealm/commit/ea843a74794829a9a2fb65efd00d895ce25c5300),
PocketRealm's own server takes turns in the same way as Rattle. Inside one process the requests of an account that change
something wait for each other. In the database they lock the same rows in the same [order](#locks) as ours. An exploration
is worked out in memory and saved in one transaction, also under its player's lock. So on one such server the cases of the
table above no longer happen. In [a trial](https://github.com/Clar17y/PocketRealm/pull/399) 74 kinds of requests met in the
same moment, many times each. They kept the rules on one such server, on two, and beside a Rattle server. The version before
broke them in 63 of these cases on its own.

Beside another website some gaps stay open, which that trial does not show. They need one account that acts on both in the
same moment. Two rests can charge for one refill of stamina or mana, and one last potion or scroll can help twice. The forge
can work on an old reading of the piece. A camp fight that starts while another one ends there can begin with old health or
without the lock. One more gap needs no second website: a raid that fails in the moment of a sign-up can still cost the
latecomer's turns.

A guild raid needs no more care there than here. That version saves a round only for the room and the attempt that it has
seen, and it leaves a cleared room before it pays. It goes on with a raid that an older server left without a deadline after
a cleared room, and it never takes the deadline away for an automatic fight.

## Locks

| Work | Key | How to take it | How to return it |
| --- | --- | --- | --- |
| Boss round | `boss_resolve:ENCOUNTER` | `SET key TOKEN EX 30 NX`, a new random token each time ([original][boss-lock]) | Delete it only if it still holds the token, in one script |
| Draw of a wheel round | `roulette:lock:ROUND` | `SET key 1 EX 30 NX` ([original][draw]) | Never. It runs out by itself |
| Weekly crowns | `leaderboard:weekly_job_lock:MONDAY` | `SET key 1 EX 600 NX` ([original][weekly]) | Delete it at the end |

Take the lock **before** the first read. The original writes the health of a boss before its guarded update, so a round
without the lock can be wiped out. Even if both servers took the lock, losing it in between can let the original
write old health over new damage. Without the lock do nothing and look again a second later.
The transaction must end at least 5 seconds before the lock does. If nobody can say whether it was saved, leave the lock.

Sign up well before a boss round. If the lock check fails or the lock is held, Rattle refuses a new seat
on an active boss unless the deadline is more than a minute away. Even after a successful check, an original
can read the roster before the signup commits. The player can pay for the seat and miss the fight.

`MONDAY` is the first day of the week in UTC as `YYYY-MM-DD`.

Rattle also locks rows in the database, in this order: the season, the boss, the raid or the round of the wheel, then the
players with their turn banks, then their guilds. What belongs to one player, such as a monster camp or the row in
`accounts`, comes after this player. A world event comes after its boss and after the players. Only if an exploration ends
the event of a boss does the boss come last, but such an event normally has no end.
Rows of one kind are sorted by the bytes of their ids (`COLLATE "C"`). Most of these locks are `FOR NO KEY UPDATE`,
which leaves the checks of foreign keys alone. A bet takes the round of the wheel with `FOR SHARE` and the draw takes it
with `FOR UPDATE`, so that no bet comes in while the round is drawn. An advisory lock for a whole job, such as the weekly
crowns, comes before any row. The draw has its lock in Redis instead. A new guild takes `pg_advisory_xact_lock(71001, 1)`
after the row of its founder. A server that changes several of these rows in one transaction should take them in the same
order. Otherwise two servers can wait for each other until PostgreSQL ends one of the transactions with `40P01`. Rattle
plays its action again then, the original answers with an error.

## The wheel

The round on the table is the one that Redis names, not the newest row.

| Key | Value | Life |
| --- | --- | --- |
| `roulette:current_round` | `{"roundId":ID,"startedAt":MILLISECONDS}` | 70 seconds |
| `roulette:resolved_round` | `{"roundId":ID,"startedAt":MILLISECONDS,"result":NUMBER}` | 5 seconds |
| `roulette:last_phase` | `betting`, `spinning` or `result` | 70 seconds |

1. **Which round.** `current_round` younger than 60 seconds counts. Without it, `resolved_round` shows the last result. Without both, a new round begins ([original][round]).
2. **A new round.** Insert the row, save it, then set `current_round`. Set it only if it is still missing, and otherwise use the round that is there. The original overwrites it. So two rounds can begin in the same moment, and one of them is forgotten.
3. **Bets** count for 50 seconds. Rattle refuses a bet aged 54 seconds or more at the last check before commit. This leaves five seconds even when the drawing clock is one second ahead. A longer delay can leave a stake unpaid.
4. **The draw** comes after 60 seconds. Take the lock, set the result and pay in one transaction. Whoever misses the lock polls the row. The pauses total at most 3 seconds. Time spent reading the database comes on top.
5. **After the draw** Rattle first tries to set `resolved_round` and delete `current_round` in one script if the table still names this round. Then it sends `casino:result` for a draw on the table. If the writer dies in between, Redis can show the result while a paid bet still looks unpaid in an open window.
6. **Phases.** Before a page changes `last_phase`, Rattle checks that Redis still holds the round and phase it read before fetching bets. It leaves a phase alone if a faster clock reached it up to one second early. The [original][phase] can repeat an earlier phase after another server advances it. A page and the server that draws can both announce `result`.
7. **Forgotten bets.** A new round can open before the last one is paid. Every second Rattle looks back one day for undrawn rounds at least 60 seconds old with bets. It tries the oldest first, drawing at most one per tick. A round no longer on the table is paid silently. The original forgets such rounds.

An original can accept a bet after payment even if only the current key expires during the draw. It then dates
the result from the time of the draw, so for five seconds the round looks young enough for bets. Nobody pays
those stakes. Conversely, if the lock expires or disappears while the round ID is still available, an original
can draw and pay again. A stop after payment can also lose the winner's peak gold and Jackpot badge.
A delayed result can reach the browser during the next round and settle the wrong bets on screen.

## Live messages

All servers use the format of `@socket.io/redis-adapter` 8.3.0 with its default names. `NAME` is a random name for each start of a server.
Repacking a recorded MessagePack value keeps its flags. Rebuilding a game message uses the default empty
flags, so the recorded example with volatility and compression changes.

| Channel | Content |
| --- | --- |
| `socket.io#/#` and `socket.io#/#ROOM#` | MessagePack `[NAME, {"type":2,"data":[EVENT, BODY],"nsp":"/"}, {"rooms":[ROOM],"except":[],"flags":{}}]`. The second channel is for messages to exactly one room. A field that is `undefined` at the original is left out |
| `socket.io-request#/#` | Questions and orders to all other servers, as JSON |
| `socket.io-response#/#NAME#` and `socket.io-response#/#` | Answers for the server `NAME`, or for all, who find theirs by its `requestId` |
| `pocketrealm:realtime:chat-message` | A chat message as JSON. Every server hands it to its own room `chat:CHANNEL` only ([original][bridge]) |

A server ignores what it sent itself. Everybody who listens to the questions **must** answer number 5, because the original waits for all listeners
before it sends a message to a place or a guild, and gives up after 5 seconds.

| Number | Meaning | Duty |
| ---: | --- | --- |
| 0 | Which connections are in these rooms? | Answer `{"requestId":ID,"sockets":[IDS]}` |
| 1 | Which rooms exist? | Answer `{"requestId":ID,"rooms":[ROOMS]}` |
| 2, 3 | Join or leave rooms | Do it for the named connections |
| 4 | End connections | Close them |
| 5 | Tell me about the connections in these rooms | Answer with `id`, `handshake`, `rooms` and `data.playerId` of each. The handshake holds no token. Say your `NAME` as `uid`, although the original leaves it out |
| others | | No answer. The original does not send them |

- **Large answers.** An answer of the Rattle server to number 5 names 10,000 connections and has 7 MiB at most. People beyond that find messages of places and guilds from other websites only in the history, and are missing in the online number after a new count.
- **Rooms** are the ID of the account, the ID of the player, `chat:world`, `chat:casino`, `chat:zone:ID` and `chat:guild:ID`.
- **Places and guilds.** Before a message to one of these rooms the original asks all servers who is in it, checks these players in the database and removes who has gone ([original][prune]). A server that follows this page asks and checks too, and then names the connections that may hear the message as its `rooms`, because every connection is also a room of its own. If a server does not answer within a second, its people find the message only in the history.
- **Ended sessions.** Send `session:revoked` to the room of the player or the account, then number 4 for the same room ([original][revoke]).
- **Pinned notes** arrive as `chat:pinned`. If its `id` is `null`, the note has gone. Rattle keeps the note for people who come later. Simultaneous posts can arrive in different orders and leave different pins on two websites until replaced. Make pin changes one at a time on one website.
- **Online numbers.** The original reports only its own connections. Rattle adds the contributions of other servers and sends the sum, with its own counts in `ownWorldOnline` and `ownZoneOnline`. It treats a message without those fields as the contribution of an original. A player's departure can leave a count out of date until the next update or recount.
- **Recounts.** While people are online Rattle reads the list of listening servers every 30 seconds. It asks them for their people after a new connection, if other servers are there than at the last complete count, if the answers did not fit that list then (one missing, or one from somebody else), if a report comes from one that was not asked, and at the first look after five minutes. As long as two servers answer without a `uid`, it asks at every look, because nobody can say which is which. So a lost report can leave a number wrong for up to five and a half minutes, or six and a half if the connection that listens was dead and a count began before the server noticed. It takes longer if an answer is missing then. No server reports two kinds of changes of a place, so the number of people there can be wrong for as long ([which ones](live/CONTRACT.md)). After a new connection Rattle also reports its own numbers once more. After a break Rattle retries an unanswered request for the server list in two seconds. After three incomplete counts it uses the replies it has and waits five minutes before trying again.

## What others keep in Redis

After a saved change Rattle asks Redis to delete these keys for every player it locked and every member of a
guild it locked. It starts the `DEL` before replying and waits up to 250 ms. On failure it queues a retry.
An old value can still be there when the answer arrives. Even a successful deletion can race an original
that read the old row and fills the cache afterwards. The lifetimes below bound that stale copy.

| Key | Holds | Life |
| --- | --- | --- |
| `equipment:stats:PLAYER` | Sum of worn items | 600 seconds |
| `guild:member:PLAYER` | Guild | 300 seconds |
| `guild:modifiers:PLAYER` | Bonuses of the guild | 90 seconds |
| `player:zone:PLAYER` | Place | 60 seconds |

A room of a raid ends when it is cleared, when the party is wiped and when the raid ends. Whoever ends it also deletes
`expedition:RUN:room:ROOM:player:PLAYER:combat` for the whole party, after the change is saved ([original][stats]). This key holds the stats
of a fighter for the room and lives 7,200 seconds. A server that stops after the change can leave it there. So whoever plays the first
round of a room deletes the keys of its fighters too. The original overwrites them in its own first round. A server that keeps such stats somewhere else uses them only for the attempt in which it wrote them.
So servers of different kinds do not know each other's. If a member changes gear in the middle of a room, a round at the other kind of server
already counts the new gear, and also new percentages for a [raid set](NUMBERS.md#bonuses-of-a-raid-set). The maximum health of that member then
changes with every round that the other kind of server plays, until the room is won.

These waiting times and limits count for all servers together:

| Key | Rule |
| --- | --- |
| `chat:rl:PLAYER:CHANNEL` | One message in 2 seconds for the world, in 1 second elsewhere. `SET key 1 PX TIME NX` |
| `training:cooldown:PLAYER` | Wait after a practice fight |
| `login:lockout:ACCOUNT` | Failed sign-ins. `INCR`, the first one also sets the life |
| `password-reset:email:ADDRESS` | Reset letters. The same rule |

An original that stops between the `INCR` and the life leaves a count without an end. A server that follows this page gives
it a full life when it next looks at it.

During a Redis outage Rattle also counts failed sign-ins in PostgreSQL. A lockout there can last its full
15 minutes from the first failure, even if Redis returns and the player signs in successfully on an original.
Two practice fights involving an original can both start before either sets the wait.
Rattle tries to set the minute's wait in Redis after trying to clear cached values and before answering.
If the server stops after saving the fight or that write fails, only Rattle may know of the wait.
The extra practice earns no prize.

## The week

1. The original does the weekly job on Monday. It takes the lock, gives crowns from its own start scores, saves new ones and sets `leaderboard:weekly_job_ran:MONDAY`.
2. A server with its own start scores waits 15 minutes. Check each realm separately. If the job has run and that realm has crowns for the past week, the server only saves new start scores for it.
3. If the job has not run, it takes the lock, deletes the mark `leaderboard:weekly_snapshot:REALM` for every realm, and then gives the crowns. An original that starts later gives none for this week, also if this server stops in the middle. It writes new marks when it does its next job. Another server that follows this page goes on with the rest.
4. If the job has run but a realm has no crown for the past week, its mark may have been missing, for example because of step 3 on the Monday before. Under the lock Rattle records which realms lack crowns. It uses its previous scores for those realms, keeping the decision across restarts. Leave the original's new marks for next Monday.

The two servers save their start scores at different times. If the original awards this Monday and Rattle
the next, gains between the snapshots can count for neither week. Players keep their experience.
Conversely, a realm without crowns can make the same points count for two weeks in two cases.

- **A quiet week.** Nobody has gained anything, and the original rightly gives no crowns. If players gain their first points before this server looks, it gives crowns for the quiet week. It looks 15 minutes after midnight, or later if it was not running then.
- **A late start.** The original had no marks, and this server starts in the middle of the week. Then it counts everything up to this moment for the past week. The original counts what was gained since Monday again for the next one.

## What stays on one website

These are limits of the original too, or cost more than they are worth.

- Any Rattle server can resume a manual fight saved in PostgreSQL while the player stays locked to that site. A late round or abandonment elsewhere leaves the lock alone. Rattle refuses a start at another site during a live fight saved by Rattle. It does not look for a fight that an original holds at another site. A start on Rattle then takes the lock, as a start on the original does.
- An original can still clear or replace that lock with a stray round, an abandonment or another start, so Rattle discards the displaced fight without healing or unlocking the player and the same room can start again for free.
- Finish a manual fight on the original before switching. With no local fight, Rattle refuses a manual start or round for a fight it sees in Redis with 409. When Redis is away the round gets 503 but another manual fight can start. Auto-Resolve checks under the player lock and refuses with 409 for a fight or 503 for a failed check.
- An original cannot see Rattle's fight. If both fights end together, the original can pay the room a second time. Two requests on one original can do that too. [PocketRealm's newer server](#pocketrealms-newer-server) refuses the second one with 409. After a confirmed final manual round or single-site abandonment Rattle asks Redis once to delete the fight if its length and first and last 2,000 bytes still match. A change of equal length in the middle can escape this check. A crash or missed deletion can leave the original able to resume an old fight and charge again.
- All servers share the runs, the floors and the ranking of the [endless dungeon](parts/battle/CONTRACT.md#the-endless-dungeon). Only a fight that is going on there stays with the kind of server that began it, because each keeps it in a form of its own (`"server"` in `dungeon_runs.fight`). Every other server shows the run without the fight, refuses a round with 409 `DUNGEON_FIGHT_ELSEWHERE` and lets the player leave. Every change of a run has to raise its `step` and to name the old one in the `WHERE`.
- Loot that waits for space in the bag can be claimed for ten minutes with the session ID. Any Rattle server can find loot saved by Rattle in PostgreSQL. Any original can find loot saved by an original in Redis.
- Rattle counts requests per address locally. Originals count the broad API limit locally too, but share Redis limits for groups of actions such as crafting.
- After Rattle ends a season an original can still allow play from its old list. [Restart every original before resuming](HOSTING.md#mondays-and-the-end-of-a-season).
- Messages that are sent while Redis is away for more than 5 seconds reach only the own website. A short break can lose messages too: what is on its way when the connection breaks is not sent again, and a server hears nothing until it has connected again. Chat is saved and appears in the history everywhere. An order to end connections can be lost in the same ways. After a sign-out or a new password, a window on another website can then stay connected until its token ends, 15 minutes by default.
- Even with healthy Redis a writer can die after deleting a token or changing a password and before sending the order to disconnect. Before answering, Rattle queues the local notice and tries both Redis publications in turn. If a write cannot start, the notice can wait in the sending queue for up to five seconds. A Redis failure still allows a successful reply. Repeating logout with the deleted token sends no new order.
- An original can stop after a victory or the last failed raid attempt and before setting the tier wait or paying the victory bonus. A room in the activity log can still lack its experience and loot. See [what to check after a stop](HOSTING.md#after-a-stop-or-a-restore).
- A pinned note is forgotten by every server that restarts, and a server that starts later does not learn of it. An original shows a note of another website only to those who are there when it is pinned.
- If an original stops after it took a raid's deadline away, no clock moves the raid on. At round 0 an officer can still order Auto-Resolve on any website. Later a forced round on an original ends the room, but only if all enemies or the whole party are down already. This can pay a room twice: the original gives tokens, loot and guild experience before it opens the next room ([original][cleared]). If it stopped in between, the forced round gives them again. An officer can abandon the raid on any website. No test covers this. [PocketRealm's newer server](#pocketrealms-newer-server) goes on with such a raid at the next look at it if the room was cleared.
- Two bosses can appear at once if an original starts one in the same moment as another server. Two originals can do that too.

## Setting up the Rattle server

| Setting | Meaning |
| --- | --- |
| `SHARED_WORLD=1` | Follow this page. Without it the server stays alone and opens no connection to Redis |
| `REDIS_URL` | `rediss://:PASSWORD@HOST:PORT`, the same Redis as the other servers. The user name may be `default` or missing |
| `ALLOW_INSECURE_REDIS=1` | Allows `redis://` without encryption, for a private network |

The start fails with a clear message if Redis does not answer. All servers use the same `JWT_SECRET` or each its own. The tests use one.
The clocks of all servers must agree within a second.

## How it is checked

[`online/together`](../../online/together/README.md) starts two servers on one empty database with one Redis, with players on both.
Two originals are the measure. The Rattle server must do at least as well as the first and the second of a pair, and as both.

| Play | What must hold |
| --- | --- |
| `wheel` | One round for both, every bet in it, paid once and correctly, every result and bet heard once, every change of the phase heard, no bet forgotten. Between two Rattle servers `betting` and `spinning` come once in each round and `result` at most twice |
| `boss` | Each due round once, health and damage carried on, each round costs each fighter once |
| `raid` | Each due round once, each room fought before it is paid. After a wipe new clothes count on both sites |
| `companions` | A raid for one player goes on at the other website after every round. Of two equal orders in the same moment one counts, and every room and every start is paid once |
| `words` | World and place, both guild posts once in order on both websites and only the first for the member who leaves, notices, a new password, API logout, pinned notes and online numbers |
| `caches` | Clothes, guild and place changed on one website count on the other. With responsive Redis the old guild and place keys disappear before the next read |
| `crowd` | Ten players act on both websites in the same moments. Gold and items add up exactly. Turns grow back in the meantime, so the check allows for this time, a tenth more and two turns. If an original plays, a player may miss one turn for each of 40 meetings |
| `week` | Crowns once on each of five Mondays: the original first, this server first, this server alone, the original without its marks, and the original with new ones. None while somebody else holds the lock |
| `events` | No more world events than the limits allow, also when both begin one in the same moment |
| `rooms` | A room is paid once, and leaving it ends its fight everywhere. If it began on the original, the Rattle server refuses a second fight, and a round at the wrong site changes nothing |
| `faults` | Each player's bets, payouts and gold after Redis stands still or loses everything and after a server dies. A lock is left behind and a count of sign-ins has no end |

The [results](../../online/together/README.md#results) name the commit of the server that played.

Some rules are tested only in part:

- The limit of reset letters has a unit test and a trial with one server. No test sends letters through two.
- Both servers of a play use the clock of one computer. Only a trial with one server and a small Redis plays a clock that is behind.
- The wait of 15 minutes before the weekly crowns has only a unit test.
- Notices for Discord are tested only on a server that is alone. No test of two servers looks at `dedup_key`.
- No play in the laboratory had more than two servers, or servers on different computers.
- No play starts a fight on a Rattle server while an original holds one at another site.

An earlier version also replayed the ordinary recorded suites once with `SHARED_WORLD=1`. The result is not published. Eight steps went
another way than on a server that is alone. Five steps of `closed` were as in the original, because the server respected the lock of a
roulette round. In three steps of `interruptions` the original finds a broken fight in Redis and answers 503. The server took it for
a fight on another website and said so.

## Without these rules

On 29 December 2026 an original played once beside the Rattle server at `ab67c00f`, which did not know these rules yet. The record is not published.

- Every winning bet was paid twice, and each website announced another number.
- The original wiped out the damage of boss rounds that the Rattle server had played.
- Messages, notices, sign-outs and pinned notes stayed on their own website.
- Changed clothes could count up to ten minutes late on the other website.

So the two may run at the same time only if this server has `SHARED_WORLD=1` and the Redis of the original.

[redis]: https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/redis.ts#L6-L20
[stats]: https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/expeditionCombatCache.ts#L26-L68
[bank]: https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/turnBankService.ts#L131
[boss-guard]: https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/bossEncounter/resolution.ts#L302-L314
[boss-lock]: https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/bossEncounter/resolution.ts#L44-L64
[raid]: https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/expeditionRoundService.ts#L443-L457
[event]: https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/worldEventService.ts#L250-L316
[draw]: https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/casinoService.ts#L108-L209
[round]: https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/casinoService.ts#L75-L106
[phase]: https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/casinoService.ts#L211-L234
[cleared]: https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/expeditionTransitionService.ts#L43-L116
[weekly]: https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/jobs/weeklyLeaderboardJob.ts#L169-L220
[bridge]: https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/realtimeBridge.ts
[prune]: https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/socket/chatHandlers.ts#L142-L196
[revoke]: https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/socket/index.ts#L17-L31
