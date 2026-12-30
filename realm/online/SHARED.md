# One world, several servers

These are the rules for every game server that shares one PostgreSQL database and one Redis with others.
Most of them come from the original TypeScript server, which was written to run as several processes. The page says where it does less.
The Rattle server follows them, and so can any later version of the game that wants to join.

"Server" always means a program behind one website. A "site" is a place with monsters inside the game.
"The original" is PocketRealm at commit `49b2bb4e`, and the links with this name lead to its code.

## What players may expect

1. An account works on every website. Whatever is saved on one website counts on all others in the next moment.
2. Gold, items, turns and experience are never lost, doubled or spent twice, also when one player acts on two websites in the same second.
3. The casino has one wheel. Every bet is paid exactly once, no matter where it was placed and who draws the number.
4. A boss fights one round when it is due, with everybody who signed up anywhere, and keeps the damage of every round.
5. A guild raid moves on once for each due round.
6. Everybody hears every message of a room once, on all websites. Nobody hears a guild or a place after leaving it.
7. Signing out and a new password close the live connections on all websites. Only a break of Redis at that moment can prevent it, also a short one. Then a window on another website stays connected until its token ends.
8. Weekly crowns are given once. World events and bosses keep to their limits.
9. If one server stops at any moment, the others go on. The round it was playing waits for 30 seconds at most, and the weekly crowns for 15 minutes. Only a raid can need an order of an officer.
10. If Redis is away, nothing that is saved is lost or doubled. The wheel, boss rounds and weekly crowns wait until it is back. Only bets that are still unpaid after a day stay unpaid. An original gives up on Redis after about 26 seconds ([original][redis]) and has to be restarted first. A chat message can end it even earlier, see [the hosting instructions](HOSTING.md#several-servers-for-one-world).

[What stays on one website](#what-stays-on-one-website) has the exceptions in detail.

## The database decides

Redis tells the servers who does something. PostgreSQL makes sure that it happens only once. Every change must be safe
even if a lock in Redis has run out.

| What | Rule |
| --- | --- |
| Any change | One transaction. Either lock the row before reading it, or name the value that was read in the `WHERE` of the update. Never write back a number that was read without a lock |
| Gold and counters | `SET gold = gold + $1`, never an absolute value |
| Turn bank | Lock `turn_banks`, or compare its three old values ([original][bank]) |
| Boss round | Update only `WHERE round_number = OLD AND status = 'in_progress'` ([original][boss-guard]) |
| Raid round | Update only `WHERE round_number = OLD AND status = 'in_progress' AND next_round_at IS NOT NULL` ([original][raid]) |
| Wheel | Set the result only `WHERE result IS NULL`, in the same transaction as the payouts |
| Crowns | The key of player, category, week and realm is unique. Insert with `ON CONFLICT DO NOTHING`, and only if this category has no crowns yet for the week and the realm |
| World event | Check the limits and insert in one `SERIALIZABLE` transaction ([original][event]). A failure with `40001` means that somebody else was first |
| Discord notice | `dedup_key` is unique |

Every room of a raid begins at round 0, and somebody may still hold the round 0 of the room before. So whoever clears a room
leaves a round number for half a second that the old room never had, the last one plus one, and only then sets 0.

## Locks

| Work | Key | How to take it | How to return it |
| --- | --- | --- | --- |
| Boss round | `boss_resolve:ENCOUNTER` | `SET key TOKEN EX 30 NX`, a new random token each time ([original][boss-lock]) | Delete it only if it still holds the token, in one script |
| Draw of a wheel round | `roulette:lock:ROUND` | `SET key 1 EX 30 NX` ([original][draw]) | Never. It runs out by itself |
| Weekly crowns | `leaderboard:weekly_job_lock:MONDAY` | `SET key 1 EX 600 NX` ([original][weekly]) | Delete it at the end |

Take the lock **before** the first read. The original writes the health of a boss before its guarded update, so a round
without the lock can be wiped out. Without the lock do nothing and look again a second later.
The transaction must end at least 5 seconds before the lock does. If nobody can say whether it was saved, leave the lock.

`MONDAY` is the first day of the week in UTC as `YYYY-MM-DD`.

## The wheel

The round on the table is the one that Redis names, not the newest row.

| Key | Value | Life |
| --- | --- | --- |
| `roulette:current_round` | `{"roundId":ID,"startedAt":MILLISECONDS}` | 70 seconds |
| `roulette:resolved_round` | `{"roundId":ID,"startedAt":MILLISECONDS,"result":NUMBER}` | 5 seconds |
| `roulette:last_phase` | `betting`, `spinning` or `result` | 70 seconds |

1. **Which round.** `current_round` younger than 60 seconds counts. Without it, `resolved_round` shows the last result. Without both, a new round begins ([original][round]).
2. **A new round.** Insert the row, save it, then set `current_round`. Set it only if it is still missing, and otherwise use the round that is there. The original overwrites it. So two rounds can begin in the same moment, and one of them is forgotten.
3. **Bets** count for 50 seconds. A bet must be saved at least 5 seconds before the draw, or it is refused. The server looks at the clock just before its `COMMIT`. If the `COMMIT` itself takes longer than these 5 seconds while an original draws, the bet is saved but never paid. No test covers this.
4. **The draw** comes after 60 seconds. Take the lock, set the result and pay in one transaction. Whoever does not get the lock waits for the result in the row, for 3 seconds at most.
5. **After the draw** send `casino:result` once. If `current_round` still names this round, set `resolved_round` and delete `current_round` in one script. Until then the lock keeps others from drawing again.
6. **A phase** is announced by whoever changes `last_phase`. If Redis already names the phase that the own clock reaches within the next second, leave it and announce nothing. Among servers that follow this page only `result` can come twice. The server that draws sends it together with the number, and meanwhile a visitor of another server can find the number in the row and announce it too. An original reads and writes `last_phase` in two steps ([original][phase]), so beside one any phase can come twice.
7. **No forgotten bets.** A round with bets that is over 60 seconds old and has no result is drawn and paid, also if Redis names another one. This looks back one day and draws one round each second, the oldest first. So bets survive if Redis or all servers are away for hours. The original forgets such bets. In a shared world a server that follows this page finds them.

An original whose machine stands still for over 10 seconds in the middle of its work can break two of these rules. It can save a bet
into a round that is already paid, and after 30 seconds it can pay a round again that another server has paid for it.

## Live messages

All servers use the format of `@socket.io/redis-adapter` 8.3.0 with its default names. `NAME` is a random name for each start of a server.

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
| 5 | Tell me about the connections in these rooms | Answer with `id`, `handshake`, `rooms` and `data.playerId` of each. The handshake holds no token |
| others | | No answer. The original does not send them |

- **Large answers.** An answer of the Rattle server to number 5 names 10,000 connections and has 7 MiB at most. People beyond that find messages of places and guilds from other websites only in the history, and are missing in the online number after a new count.
- **Rooms** are the ID of the account, the ID of the player, `chat:world`, `chat:casino`, `chat:zone:ID` and `chat:guild:ID`.
- **Places and guilds.** Before a message to one of these rooms the original asks all servers who is in it, checks these players in the database and removes who has gone ([original][prune]). A server that follows this page asks and checks too, and then names the connections that may hear the message as its `rooms`, because every connection is also a room of its own. If a server does not answer within a second, its people find the message only in the history.
- **Ended sessions.** Send `session:revoked` to the room of the player or the account, then number 4 for the same room ([original][revoke]).
- **Pinned notes** arrive as `chat:pinned`. If its `id` is `null`, the note has gone. A server keeps them for people who come later.
- **Online numbers.** The original counts only its own connections and tells everybody. A server that follows this page adds the numbers of all others and sends the sum. Its own part stands in the extra fields `ownWorldOnline` and `ownZoneOnline`, so that others can add too. A message without these fields is the own part of an original, and is answered with the sum. The people of a server that was killed count for up to 30 seconds more, and for up to five minutes if an answer was missing in the last count, because somebody listens and never answers or because the connection to Redis broke.

## What others keep in Redis

After a saved change delete these keys for every player it touched, and for all members of a guild that it touched. Do it before the answer goes out.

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

These waiting times and limits count for all servers together:

| Key | Rule |
| --- | --- |
| `chat:rl:PLAYER:CHANNEL` | One message in 2 seconds for the world, in 1 second elsewhere. `SET key 1 PX TIME NX` |
| `training:cooldown:PLAYER` | Wait after a practice fight |
| `login:lockout:ACCOUNT` | Failed sign-ins. `INCR`, the first one also sets the life |
| `password-reset:email:ADDRESS` | Reset letters. The same rule |

An original that stops between the `INCR` and the life leaves a count without an end. A server that follows this page gives
it a full life when it next looks at it.

## The week

1. The original does the weekly job on Monday. It takes the lock, gives crowns from its own start scores, saves new ones and sets `leaderboard:weekly_job_ran:MONDAY`.
2. A server with its own start scores waits 15 minutes. If the job has run and the past week has crowns, it only saves new start scores for itself.
3. If the job has not run, it takes the lock, deletes the mark `leaderboard:weekly_snapshot:REALM` for every realm, and then gives the crowns. An original that starts later gives none for this week, also if this server stops in the middle. It writes new marks when it does its next job. Another server that follows this page goes on with the rest.
4. If the job has run but the past week has no crown at all, the original had no marks, for example because of step 3 on the Monday before. Then this server takes the lock and gives the crowns, but leaves the marks. The original has just written them and gives the crowns itself on the next Monday.

No crown at all does not prove that the marks were missing. So the same points can earn crowns for two weeks in two cases. Each week still has only one set of crowns.

- **A quiet week.** Nobody has gained anything, and the original rightly gives no crowns. If players gain their first points before this server looks, it gives crowns for the quiet week. It looks 15 minutes after midnight, or later if it was not running then.
- **A late start.** The original had no marks, and this server starts in the middle of the week. Then it counts everything up to this moment for the past week. The original counts what was gained since Monday again for the next one.

## What stays on one website

These are limits of the original too, or cost more than they are worth.

- A room fight by hand ends on the website where it began. Only Rattle servers share their fights with each other. If a fight began on an original, a Rattle server refuses a second one in this room with a clear message. A round that is sent there is refused in the same way and changes nothing. While Redis is away it cannot see the other fight. Then it still refuses the round, with the 503 of the original, but a second fight can begin. An original does not see the fight of a Rattle server. If both exist, a server that follows this page pays the room only once. An original can pay it a second time if both fights end within a few hundredths of a second. Two requests to one original can do that too.
- Loot that waits for space in the bag is collected where it was won.
- The number of requests for each address is counted by every server on its own.
- A season is ended on one website. The original notices it within a minute.
- Messages that are sent while Redis is away for more than 5 seconds reach only the own website. A short break can lose messages too: what is on its way when the connection breaks is not sent again, and a server hears nothing until it has connected again. Chat is saved and appears in the history everywhere. An order to end connections can be lost in the same ways. After a sign-out or a new password, a window on another website can then stay connected until its token ends, 15 minutes by default.
- A pinned note is forgotten by every server that restarts, and a server that starts later does not learn of it. An original shows a note of another website only to those who are there when it is pinned.
- If an original stops after it took a raid's deadline away, no clock moves the raid on. At round 0 an officer can still order Auto-Resolve on any website. Later a forced round on an original ends the room, but only if all enemies or the whole party are down already. This can pay a room twice: the original gives tokens, loot and guild experience before it opens the next room ([original][cleared]). If it stopped in between, the forced round gives them again. An officer can abandon the raid on any website. No test covers this.
- Two bosses can appear at once if an original starts one in the same moment as another server. Two originals can do that too.

## Setting up the Rattle server

| Setting | Meaning |
| --- | --- |
| `SHARED_WORLD=1` | Follow this page. Without it nothing changes: the server stays alone and opens no connection to Redis |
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
| `words` | World, place and guild once and in order, nothing after leaving, notices once, a new password, a sign-out, pinned notes, online numbers |
| `caches` | Clothes, guild and place changed on one website count on the other at once |
| `crowd` | Ten players act on both websites in the same moments. Gold and items add up exactly. Turns grow back in the meantime, so the check allows for this time, a tenth more and two turns. If an original plays, a player may miss one turn for each of 40 meetings |
| `week` | Crowns once on each of five Mondays: the original first, this server first, this server alone, the original without its marks, and the original with new ones. None while somebody else holds the lock |
| `events` | No more world events than the limits allow, also when both begin one in the same moment |
| `rooms` | A room is paid once, and leaving it ends its fight everywhere. If it began on the original, the Rattle server refuses a second fight, and a round at the wrong site changes nothing |
| `faults` | Redis stands still or loses everything, a server is killed while bets are open, a lock is left behind, a count of sign-ins has no end |

The [results](../../online/together/README.md#results) name the commit of the server that played.

Some rules are tested only in part:

- The limit of reset letters has a unit test and a trial with one server. No test sends letters through two.
- Both servers of a play use the clock of one computer. Only a trial with one server and a small Redis plays a clock that is behind.
- The wait of 15 minutes before the weekly crowns has only a unit test.
- Notices for Discord are tested only on a server that is alone. No test of two servers looks at `dedup_key`.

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
