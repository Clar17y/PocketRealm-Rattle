# One world, several servers

These are the rules for every game server that shares one PostgreSQL database and one Redis with others.
The original TypeScript server already follows them, because it was written to run as several processes.
This page says the same for the Rattle server, and for any later version of the game that wants to join.

The rules are fixed before the work on them begins. What each server does today is in [Today](#today).

"Server" always means a program behind one website. A "site" is a place with monsters inside the game.
"The original" is PocketRealm at commit `49b2bb4e`, and every rule links to its code.

## What players may expect

1. An account works on every website. Whatever is saved on one website counts on all others in the next moment.
2. Gold, items, turns and experience are never lost, doubled or spent twice, also when one player acts on two websites in the same second.
3. The casino has one wheel. Every bet is paid exactly once, no matter where it was placed and who draws the number.
4. A boss fights one round when it is due, with everybody who signed up anywhere, and keeps the damage of every round.
5. A guild raid moves on once for each due round.
6. Everybody hears every message of a room once, on all websites. Nobody hears a guild or a place after leaving it.
7. Signing out and a new password close the live connections on all websites.
8. Weekly crowns are given once. World events and bosses keep to their limits.
9. If one server stops at any moment, the others go on. The round it was playing waits for 30 seconds at most, and the weekly crowns for 15 minutes.
10. If Redis is away, nothing is lost or doubled. The wheel, boss rounds and weekly crowns wait until it is back.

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
leaves another round number for half a second and only then sets 0.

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
3. **Bets** count for 50 seconds. A bet must be saved at least 5 seconds before the draw, or it is refused.
4. **The draw** comes after 60 seconds. Take the lock, set the result and pay in one transaction. Whoever does not get the lock waits for the result in the row, for 3 seconds at most.
5. **After the draw** send `casino:result` once. If `current_round` still names this round, set `resolved_round` and delete `current_round` in one script. Until then the lock keeps others from drawing again.
6. **A phase** is announced by whoever changes `last_phase`.
7. **No forgotten bets.** A round with bets that is over 60 seconds old and has no result is drawn and paid, also if Redis names another one. This looks back 10 minutes. The original forgets such bets. In a shared world a server that follows this page finds them.

An original whose machine stands still for over 10 seconds in the middle of its work can break two of these rules. It can save a bet
into a round that is already paid, and after 30 seconds it can pay a round again that another server has paid for it.

## Live messages

All servers use the format of `@socket.io/redis-adapter` 8.3.0 with its default names. `NAME` is a random name for each start of a server.

| Channel | Content |
| --- | --- |
| `socket.io#/#` and `socket.io#/#ROOM#` | MessagePack `[NAME, {"type":2,"data":[EVENT, BODY],"nsp":"/"}, {"rooms":[ROOM],"except":[],"flags":{}}]`. The second channel is for messages to exactly one room |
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

- **Rooms** are the ID of the account, the ID of the player, `chat:world`, `chat:casino`, `chat:zone:ID` and `chat:guild:ID`.
- **Places and guilds.** Before a message to one of these rooms the original asks all servers who is in it, checks these players in the database and removes who has gone ([original][prune]). A server that follows this page asks and checks too, and then names the connections that may hear the message as its `rooms`, because every connection is also a room of its own. If a server does not answer within a second, its people find the message only in the history.
- **Ended sessions.** Send `session:revoked` to the room of the player or the account, then number 4 for the same room ([original][revoke]).
- **Pinned notes** arrive as `chat:pinned`. If its `id` is `null`, the note has gone. A server keeps them for people who come later.
- **Online numbers.** The original counts only its own connections and tells everybody. A server that follows this page adds the numbers of all others and sends the sum. Its own part stands in the extra fields `ownWorldOnline` and `ownZoneOnline`, so that others can add too. A message without these fields is the own part of an original, and is answered with the sum.

## What others keep in Redis

After a saved change delete these keys for every player it touched, and for all members of a guild that it touched. Do it before the answer goes out.

| Key | Holds | Life |
| --- | --- | --- |
| `equipment:stats:PLAYER` | Sum of worn items | 600 seconds |
| `guild:member:PLAYER` | Guild | 300 seconds |
| `guild:modifiers:PLAYER` | Bonuses of the guild | 90 seconds |
| `player:zone:PLAYER` | Place | 60 seconds |

These waiting times and limits count for all servers together:

| Key | Rule |
| --- | --- |
| `chat:rl:PLAYER:CHANNEL` | One message in 2 seconds for the world, in 1 second elsewhere. `SET key 1 PX TIME NX` |
| `training:cooldown:PLAYER` | Wait after a practice fight |
| `login:lockout:ACCOUNT` | Failed sign-ins. `INCR`, the first one also sets the life |
| `password-reset:email:ADDRESS` | Reset letters |

## The week

1. The original does the weekly job on Monday. It takes the lock, gives crowns from its own start scores, saves new ones and sets `leaderboard:weekly_job_ran:MONDAY`.
2. A server with its own start scores waits 15 minutes. If the job has run, it only saves new start scores for itself.
3. If not, it takes the lock, deletes `leaderboard:weekly_snapshot:REALM` for every realm, and then gives the crowns. An original that starts later gives none for this week, also if this server stops in the middle. Another server that follows this page goes on with the rest.

## What stays on one website

These are limits of the original too, or cost more than they are worth. Players see a clear message.

- A room fight by hand ends on the website where it began. Another website refuses a second one if it can see the first. If both exist, a server that follows this page pays the room only once. An original can pay it a second time if both fights end within a few hundredths of a second. Two requests to one original can do that too.
- Loot that waits for space in the bag is collected where it was won.
- The number of requests for each address is counted by every server on its own.
- A season is ended on one website. The original notices it within a minute.
- Messages that are sent while Redis is away reach only the own website. They are saved and appear in the history everywhere.
- A pinned note is forgotten by an original that restarts.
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
| `wheel` | One round for both, every bet in it, paid once and correctly, every result and bet heard once, no bet forgotten |
| `boss` | Each due round once, health and damage carried on, each round costs each fighter once |
| `raid` | Each due round once |
| `words` | World, place and guild once and in order, nothing after leaving, notices, sign-outs, pinned notes, online numbers |
| `caches` | Clothes, guild and place changed on one website count on the other at once |
| `crowd` | Ten players act on both websites in the same moments, and gold, items and turns add up exactly |
| `week` | Crowns once, in every order of starting |
| `events` | No more world events than the limits allow, also when both begin one in the same moment |
| `rooms` | A room fight goes on only where it began, and its room is paid once |
| `faults` | Redis goes away and comes back, a server is killed while it holds a lock, both servers want the same work at the same instant |

The 73 ordinary suites of the recorded yardstick, 5,754 steps, were also replayed with `SHARED_WORLD=1`. Eight steps then go
another way than on a server that is alone. Five steps of `closed` are now as in the original, because this server respects the lock of a
roulette round. In three steps of `interruptions` the original finds a broken fight in Redis and answers 503. This server takes it for
a fight on another website and says so.

## Before and after

Measured with this laboratory on 29 December 2026. The second column is the server without these rules, at `ab67c00f`.
The [laboratory](../../online/together/README.md#results) has every check of the present version.

| | Two originals | An original and the server without these rules | Now |
| --- | --- | --- | --- |
| Accounts and sign-ins on both | yes | yes | yes |
| Gold, items and turns add up | gold and items yes. When two purchases of one player meet, the original can take one turn too many, up to 7 in 80 purchases | yes | yes |
| Wheel | right, but when both open a round in the same moment, one of them is forgotten with its bets | **every winning bet is paid twice**, and each website announces another number | right |
| Boss | right | **the original wipes out the damage** of rounds that the Rattle server played | right |
| Messages, notices, sign-outs, pinned notes | heard on both | stay on their own website | heard on both |
| Online number | each server tells everybody its own | each website sees its own | this server counts everybody. The original still tells its own |
| Clothes changed on the other website | at once | at once in one direction, up to ten minutes late in the other | at once |

So the two may run at the same time only if this server has `SHARED_WORLD=1` and the Redis of the original.

[bank]: https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/turnBankService.ts#L131
[boss-guard]: https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/bossEncounter/resolution.ts#L302-L314
[boss-lock]: https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/bossEncounter/resolution.ts#L44-L64
[raid]: https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/expeditionRoundService.ts#L443-L457
[event]: https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/worldEventService.ts#L250-L316
[draw]: https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/casinoService.ts#L108-L209
[round]: https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/casinoService.ts#L75-L106
[weekly]: https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/jobs/weeklyLeaderboardJob.ts#L169-L220
[bridge]: https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/realtimeBridge.ts
[prune]: https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/socket/chatHandlers.ts#L142-L196
[revoke]: https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/socket/index.ts#L17-L31
