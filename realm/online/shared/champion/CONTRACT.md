# Champion access

Administrator grants, checkout confirmation and signed webhooks call `grant` inside a player write.
Characters on the same account share the expiry and serialize extensions by locking the account row.
Look up the payment intent before the checkout session. Reuse for the same player returns the saved purchase.
A different player gets 409, even after expiry.
A conflict leaves the transaction usable for a fresh lookup. Only a new purchase extends the
later of the current expiry and the transaction clock and unlocks the title. An administrator
keeps the audit in this transaction. Empty IDs are stored but do not identify retries. A malformed
session without either identifier has no deduplication key, as in the original.
The worker samples the grant time before waiting for the account lock. The original samples it after the lock,
so a wait can shorten the first grant here.

A signature authenticates the decimal timestamp, a period and the unchanged body with HMAC-SHA-256.
The log distinguishes signature failure from an invalid signed answer without including the event.
Compare all version-one tags in constant time for equal lengths. The last timestamp wins. Only past
timestamps older than five minutes fail the age check. Parse JSON only after verification.
Confirmation checks ownership before payment. A webhook checks event and payment before ownership.
Only paid `support_pocketrealm` sessions with the fixed product amount and currency qualify.
The webhook accepts `checkout.session.completed` and `checkout.session.async_payment_succeeded`.
Confirmation reads status in a separate action after commit. A lost reply can therefore follow a saved grant.
The [payment pool](../../app/src/payments.rt) uses one idempotency key across attempts of one checkout creation.
A new checkout request gets a new key.

The pure rules cover day conversion, the later start, signature age and the retry ceiling.
Database isolation, uniqueness, timing, provider responses and byte comparisons need runtime checks.
