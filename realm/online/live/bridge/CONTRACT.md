# Door integration

Use one Bridge with one Door on its owner thread. Pass the game clock in Unix
milliseconds. The bridge measures its own elapsed time with Instant.

1. Call pump after every look, including an empty result. It advances timers
   and consumes the door's events. No other code should take those events.
2. Pass each /socket.io/ request to request. Keep draining the same request
   queue. A completed poll can return another pipelined HTTP request.
3. Drain jobs after each operation and before sleeping. Only Lookup and Chat
   appear there, and Presence after share. The application owns worker admission and persistence. Resolve
   failed lookups with a missing membership so the next lookup can run.
4. Call apply for application answers and committed events in order. Wake the
   owner thread when these arrive.
5. After draining effects, use the signed-in socket count and distinct player list from take_online for latency metrics,
   forward the list to the friends service,
   including an empty list when the last player leaves.

Pass at most `Limits::streams()` to `Bridge::new` as the session limit.
The door excludes one slot per full group of eight from WebSocket upgrades. Polls can use those slots.
The bridge reports the wire byte count for unfinished messages to `Door::hold` for each connection.

When the server stops, call Door::shut and then stop. Every session ends at once, a waiting poll with
its last answer, and no other one opens.

The door validates origins and upgrade headers, writes the 101 response and
bounds queued writes. A failed accept or send retires its ticket. A late
close cannot affect another stream. An upgrade can deliver its first frame
in the same read as the HTTP head. Polling requests arrive with complete
bodies. Only upgraded connections send the bridge `Event::Closed`. The bridge registers no
leave callback for polls. A lost poll
can persist until a reply or timeout, and another GET can count as overlap.

The bridge uses system randomness for two independent UUIDs per opening.
Failure to obtain them refuses the opening. The bridge is system code.
Socket tests cover the interface with the door. There is no proof of kernel
behaviour, resource availability or timing.
