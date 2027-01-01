# What the servers of one world say to each other

The forms of `@socket.io/redis-adapter` 8.3.0, as [SHARED.md](../../SHARED.md) lists them. This package turns a body from Redis
into a value and back. It has no connection, no clock and no names of its own.

- A message is MessagePack, everything else JSON. Repacking the recorded messages preserves their bytes
  (`src/formats.json`, a copy of `online/together/formats.json`). Rebuilding a message uses only the default flags,
  even for the recording with volatility and compression. Our own answers differ on purpose. The handshake is empty,
  so no token leaves the server, and an answer about people names its server as `uid`, which an original ignores.
  The two oldest questions, 0 and 1, were not recorded.
- A body is read as a whole or refused. It has at most 1 MiB, 32 lists or maps around each other, and 20,000 values if it is a message.
  In a long `winningBets` or `bets` array of the event body, a flat bet with at most five fields counts as one value.
  Only an answer about who is there may have 8 MiB and 10,000 connections, because an original tells over 1 KiB about each.
  Our own answer ends at 7 MiB and 10,000 connections, and `people` says whether everybody is in it.
  Bytes, dates and short floats are refused, because no message of the game has them.
- A field that is `undefined` at the original is not in its message at all.
- Names of servers, questions, connections and players have at most 64 letters, digits, `-` and `_`. Rooms can be any text.
- A message or an order without a list of rooms is refused. An empty list means everybody, so whoever writes one has to mean it.
- Events with a name that Socket.IO keeps for itself are refused, because they would end the connections that get them.
- Numbers lose nothing up to 2^53, as in JavaScript.

`#![never_panics]` covers every function, and all of MessagePack always ends. That the bytes are the right ones is checked by the
recorded bodies, every shorter part of them, every first byte, and the sizes where the form changes.
