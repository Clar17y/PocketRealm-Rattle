# Keep the game open while a connection waits

The local game answered one connection after the other. A connection that sent nothing, or only half of a request, held up everybody for up to three seconds, and a browser opens such spare connections by itself. Five of them cost fifteen seconds. From now on a connection that waits for its own client holds up nobody. The pinned original leaves this work to Node.js, so there is nothing to compare it with.

## What everybody can rely on

- **Order.** Complete requests are handled one after the other, in the order in which they became complete. A request is complete when the program has read the end of its head and as many bytes of its body as its length says. If one look finds several, the connection that was accepted first goes first.
- **Once and whole.** The game handles a complete request exactly once, even if its client has left by then. It never sees one that is incomplete or refused. The time of a request is still the time at which the game handles it.
- **Shared work.** Boss rounds, events, payments and whatever else a party does by the clock wait for no connection. The party looks at its clock before every request, and otherwise once a second.
- **Three seconds.** A client has three seconds for its whole request, counted from the moment the program accepts the connection, and again three for taking its whole answer. Exactly three seconds are too long, as before. What has arrived is read before the time is judged, so nobody is refused because the game was busy. A complete request waits for the game without a limit.
- **Rest.** Without traffic the program sleeps.

## Limits

At most 128 connections are open. A head has at most 16,384 bytes. The reader of requests decides with the head how long a form may be at its address, so far 4,096 bytes and 12,288 for a private letter. All requests and unsent answers that the program holds together have at most 16 MiB.

Above these limits the connection leaves that has kept the program waiting for its client the longest. First the program takes what has arrived for it, so a complete request never leaves. Whoever leaves with half a request gets the refusal that three seconds would have brought. Whoever does not take an answer is cut off. While 64 complete requests wait for the game, nobody else comes in, because a newcomer could only wait as well. The other places stay for clients that still send a request or take an answer.

Waiting connections can therefore fill all places, but not keep anybody out. A newcomer gets the place of the one that has waited the longest, and a request that arrives with its connection is complete at once.

## What does not change

The limits of size, the checks of methods, headers, Host, Origin and cookies, the text and status of every refusal and the bytes of every answer are the same. So is one request for each connection. A session whose first answer cannot be sent still ends at once. An error that stops the game still stops it. Answers that are on their way then get the rest of their three seconds.

## What is proved

The kernel decides with numbers and bytes only. Its contracts state

- when a client's time is over,
- how long the program may sleep: never past the end of a client's time or the next look at the clock, not at all while a complete request waits, and at least a millisecond when nothing is due,
- which connection leaves: one that waits for its client, and none of those has waited longer,
- which request is next: a complete one, and none became complete earlier,
- when the limits are exceeded,
- when nobody else comes in: exactly while at least 64 complete requests wait,
- how many bytes to read: never more than belong to the request, and none exactly when it is complete,
- where a head ends: at its first blank line, also if that arrives in pieces,
- that Linux gets a well-formed list of the connections to watch.

The sockets, the clock, the list of connections and the calls to Linux are ordinary tested code around these decisions.

## What stays as it is

The game still does one thing at a time. While it checks a password for about a second, everybody waits. Many complete requests of one client take their turns like anybody else's. Linux keeps the part of an answer that it has already taken, also for a client that never reads it. There is no encryption, no second request on a connection and no access from another computer.

## Evidence

Unit tests cover the limits, ties and unusual orders of the decisions, and deliberate faults show that the contracts refuse wrong ones. Tests over real loopback sockets cover silent, dripping, half-closed, never reading and broken connections, a full list, answers larger than Linux takes at once, order and sleep. A driver measures the page time of an ordinary player with the proved program, before and after the change, beside 1, 10, 60 and more such clients, checks that boss rounds stay on time and stops the program in the middle of it. All older campaigns have to give the same records as before.

## Corrections of 25 December 2026

- *A form has at most 4,096 bytes and a private letter 12,288.* These two numbers belong to the reader of requests, which other areas extend for their own addresses. Waiting works the same way for every length. The limit of 16 MiB for all of them together stays.
- The list of proved rules left out when nobody else can come in, and the list that Linux gets.

## Correction of 26 December 2026

- *If all 128 connections have complete requests, others wait outside.* An answer that Linux had not taken at once would then have been the only connection that waits for its client, and would have had to leave without any time. Now the program stops at 64 complete requests.
