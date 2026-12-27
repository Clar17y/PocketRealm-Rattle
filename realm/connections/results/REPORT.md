# A silent connection used to stop the game for everybody

The local game answered one connection after the other. One that sent nothing held everybody up for three seconds, and browsers open such connections by themselves. Beside ten silent clients a page took 31 seconds. It now takes 2 milliseconds, about as long as without them.

[Player guide](../README.md) · [Contract](../CONTRACT.md) · [Proved rules](../src/lib.rt) · [Open connections](../../http/src/clients.rt) · [Reader of requests](../../http/src/lib.rt)

| Other clients | Before, ms | After, ms |
|---|---|---|
| 0 silent | 4 (8) | 3 (5) |
| 1 silent | 3,058 (3,100) | 2 (5) |
| 10 silent | 30,810 (30,810) | 2 (3) |
| 60 silent | not measured | 2 (3) |
| 120 silent | not measured | 3 (4) |
| 400 silent | not measured | 4 (5) |
| 10 slow | 30,072 (30,072) | 2 (3) |
| 400 slow | not measured | 3 (5) |
| 400 half | 49 (249) | 4 (6) |
| 400 deaf | 5 (2,044) | 4 (80) |
| 400 hasty | 28 (48) | 9 (58) |

Each cell gives the median and, in brackets, the longest time of up to 30 pages that an ordinary member of a private group opens one after the other. *Before* is the [last release without the Arena](../../vex/results/REPORT.md). The one with the Arena takes connections in the same way. A second program keeps the other clients connected and brings back whoever is refused or cut off. None of these pages was refused.

- *Silent* clients send nothing.
- *Slow* ones send one more letter of a header line every tenth of a second.
- *Half* ones stop in the middle of a request and say that nothing more will come.
- *Deaf* ones ask for the largest picture and never read it.
- *Hasty* ones leave as soon as they are connected. Every second one breaks its connection in the middle of a request.

The old program was not measured beside larger crowds once a page took more than 20 seconds. The numbers are rough. They come from [one run](before.json) of [each program](after.json) on a shared machine and say nothing about a public server.

## Still one thing at a time

The game still has one thread, and it still handles one request after the other. Only the waiting is shared. Linux says which connections have something new, the program takes what is there, and no read or write ever waits. A request counts from the moment at which it is complete. Whoever finishes a request first is first, whoever connected first.

We chose this over threads because the state of the game keeps its one writer without any lock. Rattle's library offers both.

An answer goes out as far as Linux takes it. The rest follows while the game works for others. On our test system Linux took up to a million bytes at once, and the largest picture has 240,416.

## Who leaves when it gets full

At most 128 connections are open, and all requests and unsent answers together have at most 16 MiB. Above that, the connection leaves that has kept the game waiting for its client the longest. The program first takes what has arrived for it, so a complete request never leaves. While 64 complete requests wait for the game, others stay outside. The other half of the places is for clients that still send or receive.

A flood of clients therefore pushes out its own oldest members first. A browser sends its request right after connecting, and such a player keeps the place. Whoever hesitates until 128 others have come is refused and has to send the request again. Nothing has happened in the game then. [The run after the change](after.json) also counted this. Beside 150 hasty clients 11 of 30 pages were refused when 20 milliseconds lay between the connection and the request, and 30 of 30 after 50 milliseconds. Without a pause none was.

## Three resets in a play test

A play test sent about 20,000 requests from Windows to an earlier build. Three connections were reset, and the tester could not tell why. We could not repeat it. The last release without the Arena answered 20,000 requests inside Linux, 20,000 from Windows one after the other, and 100,000 from eight Windows clients at once. One of the last failed within a millisecond, with an error that was no reset and whose number we had not recorded. No connection was reset.

One reset is known. A client that is refused after the head of its request, and is still sending a long form at that moment, can lose the refusal, because the connection closes on unread bytes. This was so before and is so now.

The game's own pages can run into this in one case. A private letter, a form of the host's desk and a problem report may be longer than 4,096 bytes, up to 12,288, 20,480 and 106,496, but only with a session of the running game. A restart ends every session. Whoever opened such a form before it and sends more than 4,096 bytes afterwards is refused with status 413 and reads only “Request refused”, if the browser shows the answer at all. A member who sends a shorter form is told that the game has restarted. In both cases nothing has happened in the game.

## How we tested this

| Check | Coverage |
|---|---|
| [Reader against its predecessor](../../http/src/tests.rt) | 12,000 altered requests, and others in pieces of several sizes, each with the same result as with the former reader |
| [Open connections](../../http/src/clients.rt) | 9 tests over real sockets: order, three seconds, a full list, large answers, half-closed and broken connections, and sleep |
| [Refusals and answers](answers.json) | 64 answers of the measured program, byte for byte the same as from the release with the Arena, which still took one connection after the other. The joined game gives the [same statuses](connection_stress.json) |
| [Order and time](connection_stress.json) | The first complete form is first, a form counts once although its client has left, and every slow client has three seconds |
| [Places](connection_stress.json) | 172 of 300 silent clients made room, the others had their three seconds |
| [Pages beside crowds](connection_stress.json) | 150 pages, each in less than 1.5 seconds, beside 150 clients of every kind |
| [Storms and kills](connection_stress.json) | 25 storms, 15 of them with a killed game: eight members sign up for a world boss at once beside every crowd. Whoever is refused asks again |
| [Boss rounds](connection_stress.json) | A round starts by itself beside every crowd, at most 2.5 seconds after its time |
| Older campaigns | The [full check](../../../scripts/verify-realm.sh) of every release repeats them and compares each result with its record |

The [driver](../../checks/connection_stress.py) starts its own synthetic games with a fixed clock, except where a round has to start by itself. After a storm it takes the same decisions in its own model, checks each with the pinned original and compares all saves. A game without work sleeps, also beside 100 silent connections. A group wakes once a second to look at the clock.

## Proof coverage

The compiler checks the [named rules](../specs/Lib.antt) for every input: when somebody's time is over, how long the game may sleep, which connection leaves, which request is next, when the limits are exceeded, when nobody else comes in, how many bytes to read, where a head ends, and that Linux gets a well-formed list of connections. The sockets, the clock and the order of these steps are tested, not proved.

All 24 deliberate faults were refused. For each of them the checker names the broken rule.

## What still holds up everybody

- **A password.** Checking one takes about a third of a second on the quiet test machine and about a second or longer on a busy one, and nobody is answered in that time.
- **Complete requests.** A client that sends many of them takes its turn with each. There is no limit for one client.
- **A flood.** Newcomers wait in front of the game while it works, and at most 64 of them come in before the next complete request has its turn. Linux keeps 4,096 places there. Beside 150 hasty clients on a busy machine they sometimes ran out. Then Linux turns newcomers away, players too, and their computers try again after a second, then after two more and after four more.
- **Memory of Linux.** What Linux has accepted for a client that does not read is not in our 16 MiB.
- Times count in whole milliseconds.
