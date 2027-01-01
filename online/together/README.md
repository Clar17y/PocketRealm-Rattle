# Two servers, one world

This laboratory starts two game servers on one empty PostgreSQL database with one Redis, and plays on both at the same time.
It shows whether they keep the [rules for a shared world](../../realm/online/SHARED.md) and for the [shared numbers](../../realm/online/NUMBERS.md).

Each server can be the original at `49b2bb4e`, a later version of it or the Rattle server. Two originals are the measure: they were written to run side by side.
Everything stays on this computer, in containers without a network.

## Run

First build the image of the [reference laboratory](../reference/README.md#run-from-the-rattle-repository-root).
Then, from the root of this repository, with `GAME` as a repository that contains the original:

```
python -B -m online.together.lab --game GAME original original
python -B -m online.together.lab --game GAME --server PROGRAM original rattle
python -B -m online.together.lab --game GAME --server PROGRAM rattle original wheel boss
python -B -m online.together.lab --game GAME --server PROGRAM --later COMMIT later rattle
```

The first server is site `a` on port 4000, the second one is site `b` on port 4001. Without names all scenarios are played that the two know.
`later` is the TypeScript server of the commit after `--later`. The laboratory builds its image from the image of the original, without a network.
A later version with other packages than the original's gets them from the registry, as the original did.
Each check prints one JSON line with `good` and what was seen. The program ends with 1 if a check fails.
`--logs FOLDER` keeps what both servers have written.

The clock is the real one, because the casino, boss rounds and sessions of both servers must agree about it. So a complete run takes about ten minutes.

## Scenarios

| Name | Play |
| --- | --- |
| [wheel](scenarios/wheel.mjs) | Six players bet in three rounds at the casino, while both sites are asked again and again. They listen for bets, results and phases. With two Rattle servers only the phase `result` may come twice. Then all of them open a round in the same moment |
| [boss](scenarios/boss.mjs) | Six fighters sign up at both sites for eight rounds. Both sites are asked at the moment when each round is due |
| [raid](scenarios/raid.mjs) | Five members of a guild go through the start and six rounds of a raid in the same way. Then both sites get the order to play a whole room at once. After a wipe a member comes back in other clothes, once in each direction |
| [companions](scenarios/companions.mjs) | One player hires four companions and fights [a raid](../../realm/online/COMPANIONS.md) at both sites in turns. Starts, rounds and rooms are ordered at both in the same moment, and only one of each may count and cost or pay something. The original has no such raids, so it sits this one out |
| [words](scenarios/words.mjs) | World and place chat, notices, a new password, API logout, pinned notes and online numbers. A guild member on each site must hear both posts once in order on the guild channel. A member who leaves hears only the first |
| [caches](scenarios/caches.mjs) | New clothes, a new guild and a journey on one site, read on the other. With Redis responding, the old guild and place keys must be present before the change and gone immediately afterwards, before reading history |
| [crowd](scenarios/crowd.mjs) | Ten players sell each of 40 items on both sites at once and change turns into gold at both |
| [week](scenarios/week.mjs) | Weekly crowns on five Mondays in a row: the original first, the Rattle server first, the Rattle server alone, the original without its marks, and with new ones. In between somebody else holds the lock. With two originals, two jobs in the same moment |
| [events](scenarios/events.mjs) | Both sites begin world events in the same moment, 25 times for each of three limits |
| [rooms](scenarios/rooms.mjs) | A room fight by hand that begins on one site and goes on at the other, and a round that is sent to the wrong site |
| [numbers](scenarios/numbers.mjs) | Somebody changes shared numbers and rows of monsters, places and recipes while both sites play. Ten seconds later every road, sign-up and raid on both must follow, and what has already begun must stay. Gear begins to ask for attribute points. Heroes put plate on at one site and take their points back at the other in the same moment, and nobody may keep plate without strength. The original does not know that table, so it sits this one out |
| [sets](scenarios/sets.mjs) | Three heroes buy raid sets at one site, put them on at the other and fight a raid at both in turns, while somebody changes what the sets give. Both shops must promise the same bonuses and every round must give exactly those. The site that began a room keeps the ones of its first round, a site of another kind already takes the new ones, and the next room has the new ones on both. The original gives no bonuses, so it sits this one out too |
| [costs](scenarios/costs.mjs) | Fights, gathering, the Arena, a boss and a raid at both sites, first at the original's prices and then at others, and trips with two other sets of chances. Every bank must lose the price of that moment, every rating must move by the K-factor of that moment, and a trip may find only what has a chance. Two rooms by hand and a boss begin before the change. Nobody spars, because the servers [find no friend](../../realm/online/parts/people/CONTRACT.md#sparring-and-arena) for that. The original does not know these numbers, so it sits this one out too |
| [balance](scenarios/balance.mjs) | The two files of the [better balanced version](../balance/README.md) change all its values and take them back while heroes fight at both sites. Both must show and use the new values within ten seconds, a value that somebody chose must stay, and in the end every row must be as before. The original sits this one out too |
| [faults](scenarios/faults.mjs) | Redis stands still for 15 seconds, Redis loses everything, a server dies while bets are open, a lock is left behind, a count of sign-ins has no end. Before each of the first three faults both sites accept bets. After each, match all accepted bets to their rows and check payouts and gold since the start for each player separately |

[formats.json](formats.json) holds what two originals say to each other through Redis, byte for byte. [formats.mjs](formats.mjs) recorded it with the original's own libraries.

A scenario makes its own players through the public addresses of the game, and prepares levels, gold and dates in the tables.
`faults` and `week` ask [lab.py](lab.py) to pause, stop or restart a container with a line that begins with `@`, and `balance` to run a file.
The original does its weekly job only in the first two minutes of a real Monday. So `week` runs that job of the original
in its own process and not in one of the two servers, also for two Rattle servers.
Some checks depend on the pair, so the numbers of checks can differ.

The later version answers a room that is played at once a few milliseconds before it lets the hero go, and refuses every action
until then with `ENCOUNTER_SITE_LOCKED`. So `costs` waits for this moment.

## Results

[`plays.json`](results/plays.json) names every check, the commits of the Rattle server and of the later version, and the SHA-256 of our program.
Scenarios that came afterwards are under `added`, each time with the commits and the program that played them.
In a pair the first server is site `a`, the second is site `b`.
The table counts the checks recorded at these commits. For new runs [results.py](results.py) checks the pair,
the requested and completed scenes, the number of checks, the exit status and whether both servers
were running at the final inspection. A failed check still appears in the table. An interrupted scene
or a missing final record prevents publication.

In the plays of `companions` with a Rattle server, the image of the later TypeScript server had been put together without a network.
So it had older packages than its lock file names: zod 3.25.76 with its built-in version 4 instead of zod 4.6.7, Express 4.22.1 instead
of 4.22.3 and socket.io 4.8.3 instead of 4.8.4. Two later servers played it with the right packages.

<!-- plays -->
| Scenario | Two originals | Original, then Rattle server | Rattle server, then original | Two Rattle servers | Two later TypeScript servers | Later TypeScript server, then Rattle server | Rattle server, then later TypeScript server |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `boss` | 7 of 7 | 7 of 7 | 7 of 7 | 7 of 7 | 7 of 7 | 7 of 7 | 7 of 7 |
| `caches` | 10 of 10 | 10 of 10 | 10 of 10 | 10 of 10 | 10 of 10 | 10 of 10 | 10 of 10 |
| `crowd` | 2 of 2 | 2 of 2 | 2 of 2 | 2 of 2 | 2 of 2 | 2 of 2 | 2 of 2 |
| `events` | 5 of 5 | 5 of 5 | 5 of 5 | 5 of 5 | 5 of 5 | 5 of 5 | 5 of 5 |
| `faults` | 8 of 11 | 13 of 13 | 12 of 12 | 14 of 14 | 8 of 11 | 13 of 13 | 12 of 12 |
| `raid` | 17 of 17 | 17 of 17 | 17 of 17 | 17 of 17 | 17 of 17 | 17 of 17 | 17 of 17 |
| `rooms` | 4 of 4 | 6 of 6 | 6 of 6 | 6 of 6 | 4 of 4 | 6 of 6 | 6 of 6 |
| `week` | 1 of 1 | 6 of 6 | 6 of 6 | 6 of 6 | 1 of 1 | 6 of 6 | 6 of 6 |
| `wheel` | 6 of 8 | 8 of 8 | 8 of 8 | 8 of 8 | 7 of 8 | 8 of 8 | 8 of 8 |
| `words` | 11 of 14 | 14 of 14 | 13 of 14 | 14 of 14 | 11 of 14 | 14 of 14 | 13 of 14 |
| `balance` | not played | not played | not played | 13 of 13 | 13 of 13 | 13 of 13 | 13 of 13 |
| `costs` | not played | not played | not played | 8 of 8 | 8 of 8 | 8 of 8 | 8 of 8 |
| `numbers` | not played | not played | not played | 20 of 20 | 20 of 20 | 20 of 20 | 20 of 20 |
| `sets` | not played | not played | not played | 8 of 8 | 8 of 8 | 8 of 8 | 8 of 8 |
| `companions` | not played | not played | not played | 20 of 20 | 20 of 20 | 20 of 20 | 20 of 20 |

Checks that failed:

- Two originals, `faults`: bets from before the loss are paid once
- Two originals, `faults`: bets at a dead server are paid once
- Two originals, `faults`: nobody has paid a round again until the end
- Two originals, `wheel`: bets that open a round in the same moment are all drawn
- Two originals, `wheel`: no bet is left in a forgotten round
- Two originals, `words`: everybody sees all people of both sites online
- Two originals, `words`: and all people of a place
- Two originals, `words`: and everybody who comes there later
- Rattle server, then original, `words`: and everybody who comes there later
- Two later TypeScript servers, `faults`: bets from before the loss are paid once
- Two later TypeScript servers, `faults`: bets at a dead server are paid once
- Two later TypeScript servers, `faults`: nobody has paid a round again until the end
- Two later TypeScript servers, `wheel`: no bet is left in a forgotten round
- Two later TypeScript servers, `words`: everybody sees all people of both sites online
- Two later TypeScript servers, `words`: and all people of a place
- Two later TypeScript servers, `words`: and everybody who comes there later
- Rattle server, then later TypeScript server, `words`: and everybody who comes there later
<!-- end of plays -->

`words` pins its note on site `a` and looks for it on site `b`. So this weakness of the original shows only when an original or its later version is site `b`.
Two of the checks that two originals pass look only at the answers of a Rattle server, so they cannot fail there.

## How many commands Redis gets

Many hosts of Redis charge for each command or allow only so many. So we counted what two servers send while nobody plays.
A connection with `MONITOR` beside them saw every command. Where a page was open, the count began 50 seconds after it had opened.
Each row is one run. "Before" is the last version that asked for everybody every 30 seconds, and "now" follows
[the newer rule](../../realm/online/live/CONTRACT.md). [`commands.json`](results/commands.json) has the SHA-256 of both programs.

| Servers | Rattle program | Open pages | Minutes | Looks at the list of servers | Questions | Answers | `PING` | Together |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Two Rattle servers | before | one | 11 | 44 | 44 | 44 | 0 | 132 |
| Later TypeScript server and Rattle server | before | one | 11 | 22 | 22 | 22 | 0 | 66 |
| Two Rattle servers | now | one | 11 | 44 | 4 | 4 | 36 | 88 |
| Later TypeScript server and Rattle server | now | one | 11 | 22 | 2 | 2 | 20 | 46 |
| Two Rattle servers | now | none | 6 | 0 | 0 | 0 | 24 | 24 |
| Later TypeScript server and Rattle server | now | none | 6 | 0 | 0 | 0 | 12 | 12 |

Every action of a player adds its own commands. They are not counted here.

## What two originals do not manage

These reasons come from reading the source of the original. Its gaps can make a check fail for two copies of it, and some also if one
original plays beside a Rattle server. The results above show which checks failed. Whether two copies open two rounds at the wheel
depends on the moment. The later version has the same gaps.

Three of the failed checks can fail without a gap of their own. In `faults` the two later checks of the bets count all bets since the
beginning. In the runs that failed only the round lost with Redis had no result, and every other bet was paid once. In `wheel` the last
check looks for forgotten rounds in the whole world, so it finds that same round again. For two later TypeScript servers this was
the only check of `wheel` that failed. We read all this in the output of the runs, which is not published.

| Check | Reason |
| --- | --- |
| Online numbers | Each process [counts only its own connections](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/socket/chatHandlers.ts#L26-L37) and tells everybody |
| A pinned note for people who come later | Each process [keeps notes in its own memory](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/socket/chatHandlers.ts#L9-L10) |
| Bets from before Redis lost everything | [Only Redis names the round](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/casinoService.ts#L75-L106), and a round without a name is forgotten with its bets |
| Bets that open a round in the same moment | Both processes can begin a round, and the one that Redis does not name is forgotten with its bets |
| Exact turns in `crowd` | A purchase that waited for another one [counts with the time from before it waited](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/turnBankService.ts#L131), and can cost one turn more. The check allows one turn for each meeting, up to 40 for each player, if an original plays |
