# Outside HTTPS calls

The first `Trust::load` caches the result of reading the PEM bundle at `SSL_CERT_FILE`, even on failure.
Restart after replacing it. `Host` binds one authority and allows one pending name lookup per instance.
A lookup can outlive the request. The next call on that host waits for the outstanding result.
Public reach requires every resolved address to be public before connecting to one of those
addresses. It conservatively rejects mapped, tunnel and special-use ranges. Only TLS 1.3 is supported. TLS checks the original host.
A push service limited to TLS 1.2 gets no message. The sender reports status zero and keeps the subscription.
There is no redirect. The deadline covers lookup through response.
Mail uses exchange for a separate transfer allowance. Headers have lowercase names in answers.
Host::connect returns the checked TLS stream for protocol upgrades.
Content length, chunks and connection close share one wire budget including headers.
Host::with_response_limit selects it in bytes. The default is 65,536. The bot uses 1,048,576.
Up to four informational responses share that budget with the final response.
An upgrade (101) is refused by the response reader.
A close-delimited response needs room to detect the end. Incomplete answers give None.

`Queue::start` takes a worker count, a waiting capacity and a shared function. Running jobs occupy no waiting places.
With `Queue::keyed`, one job can run per player, up to the configured limit per service.
If the first job for a player waits for its service, later jobs for that player wait too.
Other players can pass. Workers skip jobs marked `Wait` and run `Free` jobs without taking either slot.
Finishing a keyed job frees both slots under the queue lock and wakes all waiting workers.
`put` returns false on full or stopped. `try_put` reports which happened under the queue lock.
`stop` discards waiting work and interrupts retry delays. Active calls finish
under their own deadlines. `dropped` counts rejected and discarded items once. `unfinished` counts
shutdown drops and still running work for the separate mail report.

The pure package proves the admission predicate's bound, remaining byte count and exclusion of line breaks
from visible bytes. Address policy, URL parsing, response framing, scheduling, trust and
timeouts are tested properties outside those clauses.
