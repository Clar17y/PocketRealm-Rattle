# Account letters

The server starts one sender when RESEND_API_KEY is nonempty. Without it the server reports
once at `info` that it sends no mail. The sender reports delivery failures and the final drop count at `error`.
Mail never changes the HTTP response to a committed action.
The comparison program confines configured delivery to a closed loopback port.

| Setting | Default |
| --- | --- |
| EMAIL_FROM | noreply@pocketrealm.gg |
| APP_URL | http://localhost:3002, but a hosted server needs a value |
| RESEND_URL | https://api.resend.com/emails |
| SSL_CERT_FILE | /etc/ssl/certs/ca-certificates.crt |

The HTTPS URL accepts a DNS name, IPv4 or bracketed IPv6, subject to the TLS name check.
The port is optional and the path defaults to `/`. No redirects.
The request target, authority and bearer key contain only visible ASCII bytes. The account's
email address and the sender are JSON strings, never inserted into HTTP headers. The link uses
the configured application URL and a fresh hexadecimal token.

## What the letters say

The server sends the letters of the later original, PocketRealm since its
[pull request 396](https://github.com/Clar17y/PocketRealm/pull/396). The pinned version sent others.
Each letter has a header picture, one button and the website's font, and its text once more without HTML.
In HTML the name of the character has the original's four escapes, which leave apostrophes and whitespace alone.

- The pictures and the font are files below `APP_URL/email`. A website from before that change does not have them.
  Mail programs then show the title as text.
- Mail programs load a font only from the address that has it. If `APP_URL` redirects, the font is missing.
- The letter that confirms an address promises 3 days of Champion only to an account that has not had them.
- With an address alone in `EMAIL_FROM`, the inbox shows the name PocketRealm. `Name <address>` sets another one.

## Sending

A write attempt owns one deferred enqueue. The worker releases it only on success after COMMIT
or after confirming the saved receipt. Rollback, refusal, abandoned attempts and unresolved
commits discard it. There is no durable outbox. Crashes can lose pending letters, and a remote
failure after delivery can leave its outcome unknown.

The queue holds at most 256 waiting letters in addition to the one in progress. The sender takes
no database connection and releases the queue lock before network I/O. A full queue discards
the new letter. SIGTERM closes admission, discards waiting letters and wakes retry waits. The
current attempt can finish within the server's shared 20 seconds. The final count includes
queued letters, subsequent drops and any unfinished attempt at the deadline.

Only the reviewed TLS 1.3 stream and the system-clock root verifier are used. DNS, TCP and the
handshake share ten seconds. Writing and reading share another twenty. The entire HTTP response
is limited to 65,536 bytes, including framing. A 2xx succeeds if the sender can confirm the end
within that limit. A response delimited by connection close must use fewer than 65,536 bytes.
Only 409, 429 and 500 through 599 retry, with delays of two and ten seconds. A final failure is
logged once as a numeric status (0 for transport or framing failure). A full queue logs `Mail: full`.

Each letter has its own `Idempotency-Key` of 128 random bits written as 32 hexadecimal digits.
Retries reuse it. A retry within 24 hours relies on
[Resend's idempotency policy](https://resend.com/docs/dashboard/emails/idempotency-keys) to prevent
duplicates. A custom `RESEND_URL` may ignore the key. The original calls `resend.emails.send`
once per letter without supplying an idempotency key.

## Evidence

The [pure crate](pure/src/lib.rt) builds the two letters and bounds retry delays.
The [shared HTTPS client](../https/CONTRACT.md) handles transport and queue admission. Socket, trust store, thread and transaction behavior are checked by
[the closed trial](../trial/mail.py). [The comparison](../../checks/letters.mjs) builds 48 letters for
eight names and two websites. Each has to equal [the one that the later original's code wrote](letters.json.gz)
in every field. Neither check requires a provider account.
