# The Redis of a shared world

[One world, several servers](../SHARED.md) says what the servers tell each other. This package only carries it.
Without `start`, `shared()` gives `None`, and there is no thread and no connection.

## Connections

`start` needs a Redis from version 6.2 on. For 10 seconds it tries again as long as nobody answers or Redis still loads
its data. Everything else ends the start at once. The first connection stays for the first question.
With `rediss://` the server speaks only TLS 1.3 and checks the certificate for the host with the roots in `SSL_CERT_FILE`.
The password goes out after that. `AUTH` has to answer `OK`. Surplus input already waiting after `AUTH` or the initial
`PING` ends the connection before another command can use it.

Whoever asks takes an idle connection or opens one, so there are never more than threads that ask in the same moment.
One that nobody has used for 60 seconds ends within the next 10. If a host has several addresses, each gets its share of
the time. One thread looks up the name for everybody who waits, because the system does that without a limit. Each new
connection begins a new lookup, unless one is under way. If the last one took longer than a question can wait less 100 ms, or if
the one under way has run for so long, it gets half of the time, and then the last address counts. A lookup that ends without
an address does not replace a known one. An address is known for 30 seconds.

## Questions

`within` is the whole time of `ask`, from the name of the host to the end of the answer.
Redis gives its answers no numbers. So a connection serves the next question only after one complete answer, and only if
nothing has come since. A late, half or strange answer ends it.
One answer has at most 2 MiB, one text 1 MiB, a list 10,000 elements and lists inside each other a depth of 8.

`Away` does not say what Redis has done. A command can still run after its time, and a lock can stand until it runs out.
After a failure everybody gets `Away` at once for a second, and all idle connections end. If Redis only refuses a
command, just that connection ends. The same holds if the time runs out for a question that had less than 100 ms,
because that says nothing about Redis. `lock` takes nothing but `OK` for a lock, and `unlock` removes only the own one.

## Notices

`publish_now` tries directly for up to half a second. If the pool rests or no connection opens,
it calls `send`. Once a write starts, even a missing answer only adds to the count of possible losses.

`send` never waits. One thread keeps the order and sends up to 64 commands at once. 4,096 commands or 16 MiB can wait.
A message goes out at most once. It is dropped after 5 seconds, when the queue is full, and when its connection breaks.
A key to delete is never dropped, except beyond 65,536 of them during one outage. Then each goes out once, before
everything else. Every command other than `DEL` counts as a message.
If Redis is there but refuses to delete, for example because it cannot save, the messages go on without the keys. The
keys are tried again after 1, 2 and then every 4 seconds.

## Listening

`listen` starts one thread with a connection of its own. `joined` comes once all names are confirmed, and again after
every new connection. Messages before that count as lost. After 30 seconds of silence the thread sends a `PING` and
waits 5 seconds for a sign of life. A refusal is one too, because a Redis that cannot save refuses even a `PING`.
A connection that is given up ends for Redis at once. Otherwise the others would wait for its answers.
The pauses between two tries grow from 0.2 to 5 seconds.

## Stopping

`stop` first ends the connection that listens, including one still waiting for confirmations. A new connection must
give the server a handle to close it before it subscribes, and cannot do so after the stop. Then what
waits in `send` gets one second. If Redis was away, there is one more try, also in the second in which nobody else asks.

The log gets the code of a refusal, such as `WRONGPASS`, and never its text, which can repeat a key, a value or the password.
All of this is tested in the package and in [the trials](../trial/link.py). Nothing of it is proved.
