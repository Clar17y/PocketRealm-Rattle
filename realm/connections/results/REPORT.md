# A silent connection used to stop the game for everybody

The local game answered one connection after the other. One that sent nothing held everybody up for three seconds, and browsers open such connections by themselves. Beside ten silent clients a page took @OLD10@ seconds. It now takes @NEW10@ milliseconds, about as long as without them.

[Player guide](../README.md) · [Contract](../CONTRACT.md) · [Proved rules](../src/lib.rt) · [Open connections](../../http/src/clients.rt) · [Reader of requests](../../http/src/lib.rt)

| Other clients | Before, ms | After, ms |
|---|---|---|
@ROWS@

Each cell gives the median and, in brackets, the longest time of up to 30 pages that an ordinary member of a private group opens one after the other. *Before* is the [previous release](../../vex/results/REPORT.md). A second program keeps the other clients connected and brings back whoever is refused or cut off.

- *Silent* clients send nothing.
- *Slow* ones send one more letter of a header line every tenth of a second.
- *Half* ones stop in the middle of a request and say that nothing more will come.
- *Deaf* ones ask for the largest picture and never read it.
- *Hasty* ones leave as soon as they are connected. Every second one breaks its connection in the middle of a request.

The old program was not measured beside larger crowds once a page took more than 20 seconds. The numbers come from [one run](before.json) of [each program](after.json) on a busy machine. They say nothing about a public server.

## Still one thing at a time

The game still has one thread, and it still handles one request after the other. Only the waiting is shared. Linux says which connections have something new, the program takes what is there, and no read or write ever waits. A request counts from the moment at which it is complete. Whoever finishes a request first is first, whoever connected first.

We chose this over threads because the state of the game keeps its one writer without any lock. Rattle's library offers both.

An answer goes out as far as Linux takes it. The rest follows while the game works for others. On our test system Linux took up to a million bytes at once, and the largest picture has 240,416.

## Who leaves when it gets full

At most 128 connections are open, and all requests and unsent answers together have at most 16 MiB. Above that, the connection leaves that has kept the game waiting for its client the longest. The program first takes what has arrived for it, so a complete request never leaves. While 64 complete requests wait for the game, others stay outside. The other half of the places is for clients that still send or receive.

A flood of silent clients therefore only pushes out its own oldest members and slow players. An ordinary request arrives in one piece and is complete at once.

## Three resets in a play test

A play test sent about 20,000 requests from Windows to an earlier build. Three connections were reset, and the tester could not tell why. We could not repeat it. The previous release answered 20,000 requests inside Linux, 20,000 from Windows one after the other, and 100,000 from eight Windows clients at once. One of the last failed within a millisecond, with an error that was no reset and whose number we had not recorded. No connection was reset.

One reset is known. A client that is refused after the head of its request, and is still sending a long form at that moment, can lose the refusal, because the connection closes on unread bytes. The game's own pages send no form of that length. This was so before and is so now.

## How we tested this

| Check | Coverage |
|---|---|
| [Reader against its predecessor](../../http/src/tests.rt) | 12,000 altered requests, and others in pieces of several sizes, each with the same result as with the former reader |
| [Open connections](../../http/src/clients.rt) | 9 tests over real sockets: order, three seconds, a full list, large answers, half-closed and broken connections, and sleep |
| [Refusals and answers](connection_stress.json) | 64 answers of the whole program, byte for byte the same as before |
| [Order and time](connection_stress.json) | The first complete form is first, a form counts once although its client has left, and every slow client has three seconds |
| [Places](connection_stress.json) | 172 of 300 silent clients made room, the others had their three seconds |
| [Pages beside crowds](connection_stress.json) | 150 pages, each in less than 1.5 seconds, beside 150 clients of every kind |
| [Storms and kills](connection_stress.json) | 25 storms, 15 of them with a killed game: eight members sign up for a world boss at once beside every crowd |
| [Boss rounds](connection_stress.json) | A round starts by itself beside every crowd, at most 2.5 seconds after its time |
| Older campaigns | All 53 gave the same records as the program before this change |

The [driver](../../checks/connection_stress.py) starts its own synthetic games with a fixed clock, except where a round has to start by itself. After a storm it takes the same decisions in its own model, checks each with the pinned original and compares all saves. A game without work sleeps, also beside 100 silent connections. A group wakes once a second to look at the clock.

## Proof coverage

The compiler checks the [named rules](../specs/Lib.antt) for every input: when somebody's time is over, how long the game may sleep, which connection leaves, which request is next, when the limits are exceeded, when nobody else comes in, how many bytes to read, where a head ends, and that Linux gets a well-formed list of connections. The sockets, the clock and the order of these steps are tested, not proved.

All @FAULTS@ deliberate faults were refused. For each of them the checker names the broken rule.

## What still holds up everybody

- **A password.** Checking one takes about a second, and nobody is answered in that time.
- **Complete requests.** A client that sends many of them takes its turn with each. There is no limit for one client.
- **Memory of Linux.** What Linux has accepted for a client that does not read is not in our 16 MiB.
- Times count in whole milliseconds.
