# Offline bot lab

Follow the [reference lab setup](../reference/README.md#run-from-the-rattle-repository-root) through the image build. Run the commands below from the repository root. Replace `game` with the path to a local Git repository containing revision 49b2bb4e. The wrapper reads the original source from the commit. It compiles that source and runs both sides in a container with only loopback. All accounts and credentials are fixtures. No live bot configuration is needed.

```
python -m online.bot.lab --game game test
python -B -m unittest online.bot.test_lab
python -m online.bot.lab --game game replay start lookup
python -m online.bot.lab --game game record pure-xp
python -m online.bot.lab --game game --bot ./discordbot replay start
```

Use `replay` without names to run every applicable suite. With `--bot`, supply a Linux x86-64 executable. Use `record` only to replace reference files with results from the original. Both labs require at least one suite name for `record`. Use `--output DIR` before `record` to save a separate copy. The lab exits with 0 for success, 1 for a completed replay with differences and 2 for a failed run. The launcher checks for a completion marker before accepting 1.

The standalone `test` checks the comparison, Discord requests and runner exits. The Python tests check both launchers without starting containers.

## Host commands

Run `python -m online.bot.lab --game game record setup emojis` in the same closed lab.
Use `replay setup emojis` with the original and then with `--bot ./botstandstill`.
Each step launches the command afresh. A repeat or continuation keeps the preceding
Discord state and setup file. The other steps reset both.

| Suite | Steps | Coverage |
| --- | ---: | --- |
| setup | 23 | Roles, permission overwrites, starter titles and authors, webhook creation and reuse, AutoMod conflicts, local settings and failures |
| emojis | 49 | PNGs in both folders, existing names, upload bodies, required and optional settings, failures and retries |

The main lane ends with stdout and the masked setup file. The comparison checks the exit code
and keeps all requests in order. Only the original setup script uses plain fetch, so the library
user agent check is skipped for that script. It stops on a rate limit. Emoji uploads wait and
retry. A setup that sends a second welcome message or patches the trigger type differs.
An uploader that omits the base64 padding or drops existing names differs.

The setup file must have mode 0600 on the native side. The lab supplies a private umask for the
original. The original uploader runs at silent log level. Its generated source entries become
the expected DISCORD_EMOJI_MAP line, sorted by name. Diagnostic text on stderr is checked for
fixture secrets and then discarded.

## Recordings

Each file in `recordings` is a gzip compressed JSON array. Each entry is one step, in order. Cases live in `cases`. A wire suite starts a new bot and normally adds a ready step. A case supplies the event and game answers. It can schedule a Discord failure by method and route, reject a Redis operation or stop the bot. Unexpected requests, unused Discord faults and leftover game answers fail the run. Unused Redis faults do not.

Use `python -m online.bot.lab --game game replay malformed malformed-duel` to replay successful HTTP responses with a maintenance page, an empty object or a null field. Each interaction starts with fresh input. The counts include the ready step.

| Suite | Steps | Coverage |
| --- | ---: | --- |
| malformed | 46 | Link, notice settings, ticket actions, report form, skills, wiki and catalogue lookups |
| malformed-duel | 10 | Challenge, acceptance by the target and the first replay page |

The cases vary writes and subsequent reads separately. Some interactions end with only a deferral and a game request. Wiki and catalogue choice lists return no choices without calling the game, so each has one step.

The five `pure-*` suites call the original compiled exports. Each entry holds module path, export name, arguments and value or exception. Maps become ordered pairs. Card builders use their own JSON conversion. The XP cases also include normalized text when the original returns a fingerprint. The lab checks the text against that fingerprint. In `pure` mode a replacement reads one JSON object per line with `path`, `name` and an `args` array. Each reply is a line containing a JSON object with a `value` field or the object `{"error": true}`. Both calls must succeed or both must fail. The lab ignores error wording and normalized text. For the wire suites the replacement receives the environment of the original, and the argument `register` for registration.

Wire entries contain a step name, ordered requests grouped in `lanes`, allocated IDs, Redis commands and idle reads. Exits record the exit code and signal. The main lane preserves interaction order across both services. The three jobs may interleave. Each keeps its own order. Generated IDs bind by kind and occurrence, including references in paths and message text. The comparison checks request counts, methods, paths, decoded query parameters, JSON values, audit reasons, identify and resume data and observed close codes. Object key order is immaterial. Array order matters. The comparison test mutates a request sequence and swaps two independent jobs.

Initial reads and scripted job reads count. Other empty timer polls are checked for the expected method, route, query and absence of a body. `idle` lists these polls without timestamps for inspection only. Redis is diagnostic because a replacement may keep claims in memory. In the suites `redis-*` it refuses commands, so only the original can replay them. In `fatal` Discord refuses the bot for good. The original goes on asking the game, while another program has to end with status 1. Comparison skips library headers, connection properties, the bot token, game key, heartbeat jitter and logs. Paths retain test interaction tokens. Heartbeats are acknowledged except during the missed heartbeat case. Each 429 replaces the previous wait. The next request on that path with a non-429 reply may come at most 10 ms early.

## Time and scope

Wall time is fixed. The original loads `time.mjs` to divide its three job intervals by 60. Redis expiry uses the same factor on a monotonic clock. The replacement must provide equivalent lab timing for timed cases. The expiry suite includes a 60.1-second pause. Network waits use real time. Steps wait for pending replies and either a quiet period or an expected exit. Some also wait for startup, jobs or reconnects. A quiet period cannot prove the absence of arbitrarily late work.

Both labs check the bot token on Discord REST requests except interaction callbacks and webhooks. Discord bodies must contain JSON with media type `application/json`. The gateway requires `v=10` and `encoding=json` and checks the token on identify and resume. REST requests need a `User-Agent` of the form `DiscordBot (address, version)`. After sign-in a heartbeat must carry the number of an event, from the last acknowledged one to the latest one sent, or `null` while none is acknowledged. These checks happen before comparison. The gateway supports small masked client frames and JSON dispatch.

The stand-ins cover the requests exercised by the bot. The standalone lab uses hand-written game answers, including incomplete and malformed replies. It tests client behavior against those answers. It does not check live authentication, Discord permissions or rendering, game persistence or the original's preview scripts for developers.

## Bot and game together

The paired lab uses the same Discord stand-in. A local HTTPS relay forwards the bot's game requests to the running server with a repeatable request ID and, as a proxy would, with an address. Each suite has its own, because a replacement server keeps running and counts the requests of each address. The relay sends the original response bytes back to the bot and decodes a copy for comparison. The server has its own database and cache. The bot uses a separate in-memory cache. It talks to the server through the game API and inherits the lab's server settings. Outside services stay inside the lab.

Run from the root with the same game checkout and prepared images.

```
python -m online.bot.pair --game game test
python -m online.bot.pair --game game record pair-link
python -m online.bot.pair --game game replay pair-link pair-duel
python -m online.bot.pair --game game --bot ./botstandstill --server ./standstill replay pair-link
```

Pass only `--bot` or only `--server` to run one replacement beside the other original. Omit both to replay the original pair. Only the original pair may record. The paired `test` checks that removing, duplicating or changing a Discord message, a game exchange or a row causes a difference. It also checks status, outside deliveries, website replies and references to generated values.

Cases are in `pairs/cases`. Each starts with the reference world and four players, empty Redis, a new Discord stand-in and a new bot. The original game server restarts per suite. A replacement keeps running and may retain cached data. They use the same fixed clock and faster bot timers as the standalone lab. Website requests use the reference player sessions. Fixture steps change specific rows, for instance to bring a deadline forward. Most steps wait for pending traffic and a quiet period. A stop waits for exit and pending traffic. Steps expecting a job also wait for its receipt or another named event.

| Suite | Steps | Coverage |
| --- | ---: | --- |
| pair-link | 27 | Website claims, roles, player views, unlink, conflicts and expiry |
| pair-duel | 30 | Decline, fights, every replay page, deadline, two presses and a lost link |
| pair-support | 18 | Private report, website ticket, staff cards, threads, status and archive |
| pair-notices | 30 | Preferences, arena, boss, expedition, turn cap and refused delivery |
| pair-xp | 19 | Counting, cooldown, level role, staff adjustments and daily cap |
| pair-search | 29 | Catalogue, wiki, choices, misses and retired content |
| pair-trouble | 13 | Lost requests and answers, restart during role sync and ticket recovery in the original pair. After a lost registration request the Rattle bot keeps the claim for 60 seconds at lab speed. The next step allows only 12 seconds. |

Each gzip file in `pairs/recordings` holds an ordered JSON array. Each step holds bot traffic in `lanes`, issued Discord IDs, any website request and answer in `web`, before and after images of changed public game rows in `rows`, and outside deliveries in `messages`. Forwarded requests include the status and body even if the reply is lost. A `drop` records which side of the game action lost the connection. Empty successful job reads with the expected query are omitted. A refusal, a nonempty read and a write all count.

Replay binds issued Discord IDs, generated row IDs, public ticket numbers, link codes and their stored hashes across steps. It compares JSON values, request order within each lane, row contents by key and outside deliveries by destination. Comparison skips library headers, the bot token, game key, internal cache calls and timer jitter. Paths retain test interaction tokens. A difference prints the suite and paths into the comparison. A failed setup or missing prerequisite can stop a case before comparison.

In `pair-duel` the second press starts when the first reaches the relay. Each press has its own lane.
Its callback, game reply and final edit or private refusal must stay in order. Only the order between lanes is free.
The relay hands the second press to the server after the first reply. So this suite tests two overlapping presses in
the bot, not in the server. A [trial of the server](../../realm/online/trial/discord_links.py) resolves one duel twice at the same moment.

With a replacement bot, `pair-trouble` checks the [named changes](../server/bot-differences.json) on a copy
of the recording. A lost registration reply leaves the card visible and its claim held. The original
deletes both cards and posts a replacement for the unsaved registration. The replacement bot must
leave both cards alone, make two further reads of the pending ticket and report two cards at inspection.

With a replacement server, `pair-notices` expects one more field in the answer to the challenge. It names what the
defender wears, as a later version of the original does.

The server lab omits scheduled background work. The full-turn case reads the real bank through both interfaces and supplies the event that the separate sweep would queue. The bot polls, sends and acknowledges it. The lab measures requests and committed changes at step boundaries. It cannot show live client rendering, intermediate writes that cancel out within a step, or every possible order of concurrent requests.
